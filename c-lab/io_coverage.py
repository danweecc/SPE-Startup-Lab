"""Read-only execution coverage. Only offline simulators are used."""

import csv
import json
import os
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from build import build
from cat_compare import response
from core_matrix import jobs
from guest import Guest
from io_survey import apply
from lab import IO
from rx28 import configured
from unicorn import UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_MEM_READ
from unified import Unified, new_workspace, transaction

BANKS = {
    0x5000: "I2C1",
    0x5200: "I2C2",
    0x5800: "SPI1",
    0x5A00: "SPI2",
    0x6000: "UART1",
    0x6200: "UART2",
    0x7000: "PMP",
    0x9000: "ADC1",
    0x88000: "SYSTEM",
    0x81000: "INT",
}
for base, n, label in [(0x600, 5, "T"), (0x2000, 5, "IC"), (0x3000, 5, "OC")]:
    BANKS.update({base + 512 * i: label + str(i + 1) for i in range(n)})


class Coverage:
    def __init__(self):
        self.stage = "boot"
        self.data = defaultdict(set)
        self.last = {}
        self.handles = []

    def attach(self, c):
        cpu = "P" if c.peer else "M"
        state = [0] * 7 + [65535] * 7

        def log(kind, key):
            self.data[cpu, kind, key].add(self.stage)

        audit_reset = bool(os.getenv('AUDIT_RESET'))

        def record(u, op, a, size, value, _):
            k = a - IO
            rd = op == UC_MEM_READ
            if 0x70000 <= k < 0x71000:
                log("mailbox", f"{(k - 0x70000) // 4} {'read' if rd else 'write'}")
                return
            if audit_reset and not rd and k in (
                0x5040,0x5240,0x5800,0x5830,0x9060,0x9020,0x7010,0x7000,
                0x7050,0x5a00,0x5a30,0x6240,0x6200,0x9000,0xc00,0xc20,
            ):
                log("setup", f"{k:05X} {value:08X}")
            old = self.last.get((cpu, k, rd))
            if old == (self.stage, value) and not (
                0x86000 <= k < 0x861C0 or k in (0x9008, 0x7040)
            ):
                return
            self.last[cpu, k, rd] = (self.stage, value)
            base = k & ~511
            if 0x86000 <= k < 0x861C0:
                bank, b = divmod(k - 0x86000, 64)
                if rd and 16 <= b < 32:
                    log("port_read", chr(65 + bank))
                if not rd and b < 48:
                    mask = (value if b & 12 else (1 << (size * 8)) - 1) << (
                        8 * (b & 3)
                    ) & 65535
                    idx = bank if b >= 16 else bank + 7
                    prev = state[idx]
                    high = state[idx] = (
                        apply(prev, b, value << (8 * (b & 3))) & mask
                    ) | (prev & ~mask)
                    while mask:
                        j = (mask & -mask).bit_length() - 1
                        mask &= mask - 1
                        what = (
                            ("input" if high >> j & 1 else "output")
                            if b < 16
                            else ("high" if high >> j & 1 else "low")
                        )
                        log("gpio", f"R{chr(65 + bank)}{j} {what}")
            if (cpu, k, rd, self.stage) not in self.last:
                self.last[cpu, k, rd, self.stage] = True
                log("sfr", f"{k:05X} {'read' if rd else 'write'}")
                if base in BANKS:
                    log("bank", BANKS[base])
            if not rd:
                if k == 0x9008 and value & 2:
                    log("adc", "AN" + str((c.c.get(IO + 0x9040) >> 16) & 15))
                if k == 0x5A20:
                    log("spi2", f"{value >> 26 & 63:02X}")
                if k == 0x5820:
                    log("spi1", f"{value >> 8 & 255:02X}")
                if k == 0x7040 and c.c.get(IO + 0x7020) & 1:
                    log("lcd", f"{value & 255:02X}")

        h = c.u.hook_add(
            UC_HOOK_MEM_WRITE | UC_HOOK_MEM_READ, record, begin=IO, end=IO + 0xFFFFF
        )
        put = c.c.put
        self.handles.append((c, h, c.i2c.write, put))
        if isinstance(c, Guest):

            def assigned(a, v, n=4):
                if (
                    IO + 0x70000 <= a < IO + 0x71000
                    and Path(sys._getframe(1).f_code.co_filename).name
                    != "continuous.py"
                ):
                    log("host", str((a - IO - 0x70000) // 4))
                return put(a, v, n)

            c.c.put = assigned
        send = c.i2c.write

        def bus(t, x):
            send(t, x)
            dev = x[0] >> 1
            if dev in c.i2c.chips and len(x) >= 3:
                chip = c.i2c.chips[dev]
                for j in range(16):
                    if not chip.reg[j // 8] & (1 << (j % 8)):
                        log(
                            "expander",
                            f"{dev:02X} {'AB'[j // 8]}{j % 8} {chip.word >> j & 1}",
                        )

        c.i2c.write = bus

    def close(self):
        for c, h, send, put in self.handles:
            c.u.hook_del(h)
            c.i2c.write = send
            c.c.put = put
        self.handles.clear()

    def rows(self):
        return {"/".join(k): sorted(s) for k, s in sorted(self.data.items())}


def run(job):
    i, name, *_ = job
    if os.getenv("AUDIT_RESET") and not (os.getenv("AUDIT_FULL") and os.getenv("AUDIT_BOARD")):
        raise ValueError("AUDIT_RESET requires AUDIT_FULL and AUDIT_BOARD")
    with TemporaryDirectory() as td:
        path = Path(td) / "virtual.db"
        new_workspace(path, i)
        image = transaction(path)[2]
        result = {}
        for stock in (False,) if os.getenv("AUDIT_REUSE") else (True, False):
            tracker = Coverage()
            if stock:
                r = configured(job, True, True)
                r.m.ee[:] = image
                for c in (r.m, r.p):
                    tracker.attach(c)
            else:
                execute = Guest.execute

                def startup(c, budget, tracker=tracker):
                    if os.getenv("AUDIT_RESET"):
                        # Dirty SRAM and selected writable configuration fields.
                        c.u.mem_write(0, bytes([int(os.getenv("AUDIT_FILL","165"))])*32768)
                        for k in (0x5040,0x5240,0x5830,0x9020,0x7010,0x7050):
                            c.c.put(IO+k, 0x55)
                    tracker.attach(c)
                    result = execute(c, budget)
                    if os.getenv("AUDIT_RESET"):
                        assert not any(k[:2]==("P" if c.peer else "M","mailbox") for k in tracker.data)
                    return result

                with patch.object(Guest, "execute", startup):
                    if os.getenv("AUDIT_RESET"):
                        r = Unified(path, True, strict=True, software_reset=True,
                                    watchdog_ms=32, framed_spi=True)
                        assert r.m.reset_entry == r.p.reset_entry == 0xbfc00000
                    else:
                        r = Unified(path, True)
                assert {c.peer for c, *_ in tracker.handles} == {0, 1}
                if os.getenv("AUDIT_FULL"):
                    from virtual_pa import VirtualPA

                    r.features_on(1)
                    r.pa = VirtualPA(name, 8, 0.5, 25, supervised=True)
                    r.pa.bridge = True
                    r.dual_ptt(0, 1, 2)
                    if os.getenv("AUDIT_BOARD"):
                        r.peer_board()
                        r.frequency(14050)
            with r.cores(False) if stock else nullcontext():

                def advance(ms, r=r, stock=stock):
                    r.advance(r.time + ms if stock else ms)

                advance(2200 if stock else 100)
                if stock and "Standby" not in "".join(r.m.screen()):
                    advance(7400)
                for stage, event, ms in [
                    ("cat", 14050, 700),
                    ("antenna", 4, 500),
                    ("operate", 13, 700),
                    ("ptt", True, 450),
                    ("drive_trip", "trip", 900),
                    ("release", False, 500),
                ]:
                    tracker.stage = stage
                    if type(event) is bool:
                        if stock:
                            r.setptt(int(event))
                        else:
                            if os.getenv("AUDIT_FULL"):
                                r.dual_ptt(int(event), 1, 2)
                            else:
                                r.p.port[5] = 0 if event else 4096
                    elif event == "trip":
                        if stock:
                            r.board.faults.add("Drive trip")
                        else:
                            if os.getenv("AUDIT_BOARD"):
                                r.forced = 1
                            else:
                                r.m.port[0] &= ~0x4000
                    elif event > 100:
                        packet = response("ICOM", event)
                        if stock:
                            r.send(packet, 1, True)
                        else:
                            r.p.rx[1].extend(packet)
                    else:
                        r.send(bytes([85, 85, 85, 1, event, event]))
                    advance(ms)
                    if os.getenv("AUDIT_RESET"):
                        for cpu,chip in (("M",r.m),("P",r.p)):
                            for port,bit in ([(5,1),(3,6),(3,7),(6,0),(6,1),(0,7)] if cpu=="M"
                                             else [(1,14),(1,15),(5,0),(6,0),(6,1)]):
                                level=(chip.lines.get(port,0)>>bit)&1
                                tracker.data[cpu,"end",f"R{chr(65+port)}{bit} {level}"].add(stage)
                        for key,val in zip(("P0","P1","KOUT"),[*r.m.pots,r.m.i2c.word(33)>>7&1]):
                            tracker.data["M","end",f"{key} {val}"].add(stage)
                    if not stock:
                        assert not r.m.report()["permit"] and not r.p.report()["permit"]
                        tracker.data["M", "mode", str(r.mode)].add(stage)
            if not stock and os.getenv("AUDIT_RESET"):
                assert {k[2] for k in tracker.data if k[1]=="mode"} >= {"STANDBY","OPERATE","TX","FAULT"}
                assert not r.reset_events and not r.recovery_failed
                assert not any(k[0:2]==("P","mailbox") and k[2].endswith("read") for k in tracker.data)
                print(name, [k[2] for k in tracker.data if k[1]=="mode"],flush=True)
            result["stock" if stock else "candidate"] = tracker.rows()
            tracker.close()
        return name, result


def compare(data, path):
    rows = []
    for name, p in data.items():
        s, c = p["stock"], p["candidate"]
        for key in sorted(s.keys() | c.keys()):
            rows.append(
                [
                    name,
                    *key.split("/"),
                    "both"
                    if key in s and key in c
                    else "stock"
                    if key in s
                    else "candidate",
                    " ".join(s.get(key, [])),
                    " ".join(c.get(key, [])),
                ]
            )
    with path.open("w", newline="", encoding="utf8") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build cpu type resource observed stock_phases candidate_phases".split()
        )
        w.writerows(rows)


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    if sys.argv[1] == "--replay":
        data = json.loads(Path(sys.argv[2]).read_text())
    else:
        if not os.getenv("AUDIT_BUILT"):
            build(watch=True)
            if os.getenv("AUDIT_RESET"):
                build(watch=True,strict=True)
        tasks = list(jobs(Path(sys.argv[1])))
        if len(sys.argv) > 4:
            tasks = [tasks[int(sys.argv[4])]]
        data = {}
        if os.getenv("AUDIT_REUSE"):
            reuse = json.loads(Path(os.environ["AUDIT_REUSE"]).read_text())
        with ProcessPoolExecutor(int(os.getenv("AUDIT_WORKERS", "5"))) as pool:
            for name, result in pool.map(run, tasks):
                if os.getenv("AUDIT_REUSE"):
                    result["stock"] = reuse[name]["stock"]
                data[name] = result
                print(name, len(result["stock"]), len(result["candidate"]), flush=True)
        Path(sys.argv[2]).write_text(json.dumps(data, separators=(",", ":")))
    compare(data, Path(sys.argv[3]))

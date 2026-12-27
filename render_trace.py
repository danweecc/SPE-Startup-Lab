"""Original CPU1 rendering. Watch the PMP only, never intercept guest RAM writes."""

from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import sys, os, json
from pathlib import Path
from unicorn import UC_MEM_READ, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE
from core_matrix import jobs
from rx28 import configured


class Display:
    def __init__(self, c):
        self.c = c
        self.base = None
        self.ram = bytearray(65536)
        self.addr = self.ptr = 0
        self.args = []
        self.wait = None
        self.attrs = set()
        self.reset()
        c.u.hook_add(
            UC_HOOK_MEM_WRITE | UC_HOOK_MEM_READ,
            self.io,
            begin=0x1F807020,
            end=0x1F807040,
        )

    def reset(self):
        self.maps = {k: [0] * 320 for k in ("text", "attr", "new_text", "new_attr")}
        self.bursts = []
        self.count = Counter()
        self.locations = {"text": set(), "attr": set()}
        self.wait = None

    def shadow(self, plane, i):
        pos = i if plane == "text" else 320 + i % 40
        b = self.c.u.mem_read(self.base + pos, 1)[0]
        return b if plane == "text" else (b >> (i // 40)) & 1

    def io(self, u, op, a, size, v, data):
        if a == 0x1F807020 and op != UC_MEM_READ:
            self.addr = v & 3
        if a != 0x1F807040:
            return
        if self.wait:
            plane, i, new = self.wait
            self.count[plane + "_by_next"] += int(self.shadow(plane, i) == new)
            self.wait = None
        if self.addr >= 2:
            self.count["unselected"] += 1
            return
        if op == UC_MEM_READ:
            self.count["status" if self.addr else "read_data"] += 1
            return
        self.count["writes"] += 1
        v &= 255
        if not self.addr:
            self.args.append(v)
            return
        self.count[f"cmd_{v:02x}"] += 1
        if v == 0x24:
            self.ptr = self.args[0] + 256 * self.args[1]
        if v in (0xC0, 0xC4):
            ptr = self.ptr
            old = self.ram[ptr]
            val = self.args[-1]
            self.ram[ptr] = val
            if v == 0xC0:
                self.ptr += 1
            if ptr < 320 or 3200 <= ptr < 3520:
                plane, i = ("attr", ptr) if ptr < 320 else ("text", ptr - 3200)
                if plane == "attr":
                    self.attrs.add(val)
                self.count[plane] += 1
                self.locations[plane].add(i)
                self.maps[plane][i] += 1
                self.maps["new_" + plane][i] += int(val != old)
                if plane == "text":
                    now = self.c.now // 18000
                    if not self.bursts or now - self.bursts[-1][1] > 10:
                        self.bursts.append([now, now, 0])
                    b = self.bursts[-1]
                    b[1] = now
                    b[2] += 1
                if val != old:
                    self.count[plane + "_changed"] += 1
                    if self.base is not None:
                        if plane == "attr":
                            old, val = int(bool(old)), int(bool(val))
                        x = self.shadow(plane, i)
                        if x == old:
                            self.count[plane + "_old"] += 1
                            self.wait = plane, i, val
                        elif x == val:
                            self.count[plane + "_new"] += 1
                        else:
                            self.count[plane + "_other"] += 1
            else:
                self.count["outside"] += 1
        self.args.clear()

    def packed(self):
        return bytes(self.ram[3200:3520]) + bytes(
            sum((self.ram[x + 40 * y] != 0) << y for y in range(8)) for x in range(40)
        )


def trial(job):
    r = configured(job, tuner=True)
    m = r.m
    d = Display(m)
    rows = {}

    def step(label, ms, key=None, cmd=None):
        d.reset()
        if key:
            r.press(key, hold=125)
        if cmd:
            m.tx[1].clear()
            r.command(cmd)
        r.advance(r.time + ms)
        want = d.packed()
        if d.base is None:
            mem = bytes(m.u.mem_read(0, 65536))
            at = mem.find(want[:320])
            if at >= 0 and mem.count(want[:320]) == 1:
                d.base = at
        shadow = bytes(m.u.mem_read(d.base, 360)) if d.base is not None else b""
        row = dict(d.count)
        row["bursts"] = d.bursts
        if job[0] in (7, 5, 24):
            row["maps"] = d.maps
        for plane, s in d.locations.items():
            row[plane + "_cells"] = len(s)
            row[plane + "_rows"] = "".join(str(k) for k in sorted({i // 40 for i in s}))
        row["mirror"] = shadow == want
        row["emulator"] = (
            m.lcd[:320] == d.ram[:320] and m.lcd[3200:3520] == d.ram[3200:3520]
        )
        row["ms"] = ms
        if cmd == 128:
            pkt = bytes(m.tx[1])
            row.update(
                length=len(pkt),
                differing=[
                    k for k, (a, b) in enumerate(zip(pkt[9:369], want)) if a != b
                ],
                reply_ram=pkt[9:369] == shadow,
                reply_lcd=pkt[9:369] == want,
                checksum=len(pkt) >= 371
                and sum(pkt[7:369]) % 65536 == int.from_bytes(pkt[369:371], "little"),
            )
        row["screen"] = " ".join(" ".join(m.screen()).replace("~", " ").split())[:100]
        rows[label] = row

    with r.cores(False):
        step("boot", 2100)
        if "Standby" not in "".join(m.screen()):
            step("settle", 7400)
        step("idle", 1000)
        step("standby_query", 300, cmd=128)
        m.adc[5] = 85
        step("temp_step", 1200)
        step("band", 650, 3)
        step("antenna", 650, 4)
        step("operate", 700, 13)
        r.setptt(1)
        step("ptt", 400)
        step("keyed_idle", 500)
        r.setptt(0)
        step("release", 500)
        step("standby", 700, 13)
        step("menu", 700, 17)
        step("move", 500, 16)
        step("menu_query", 300, cmd=128)
        if d.base is not None:
            # Terminal differential test on a disposable board, after all observations.
            for off in [39, 359]:
                m.u.mem_write(
                    d.base + off, bytes([m.u.mem_read(d.base + off, 1)[0] ^ 1])
                )
            step("ram_only", 300, cmd=128)
    return dict(name=job[1], id=job[0], base=d.base, attrs=sorted(d.attrs), rows=rows)


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    seq = list(jobs(Path(sys.argv[1])))
    if len(sys.argv) == 2:
        print(json.dumps(trial(seq[7] if len(seq) > 7 else seq[0])))
    else:
        with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w") as f:
            for row in pool.map(trial, seq):
                print(json.dumps(row), file=f, flush=True)

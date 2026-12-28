"""Trace actual PORT bus reads and per-stage interrupt services offline."""

import csv
import ctypes as ct
import os
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from unicorn import UC_HOOK_MEM_READ
from unicorn.mips_const import UC_MIPS_REG_PC, UC_MIPS_REG_RA
from unicorn.unicorn_py3.unicorn import uclib

from checkpoint import Checkpoint
from core_matrix import jobs
from fast_blocks import library
from lab import IO
from rx28 import configured


class Observer(ct.Structure):
    _fields_ = [
        ("reg", ct.c_void_p),
        ("pc", ct.c_uint32),
        ("ra", ct.c_uint32),
        ("used", ct.c_uint32),
        ("failed", ct.c_uint32),
        ("helper", ct.c_uint32),
        ("hits", (ct.c_uint32 * 5) * 256),
    ]

    def __init__(self, c, code):
        super().__init__(
            ct.cast(uclib.uc_reg_read, ct.c_void_p), UC_MIPS_REG_PC, UC_MIPS_REG_RA
        )
        from fw import dis

        z = dis(code)
        helpers = [
            k
            for k, v in z.items()
            if v == "lw $v0, 0x10($v0)" and z.get(k + 4) == "jr $ra"
        ]
        if helpers:
            self.helper = 0x9D000000 + helpers[-1]
        h = ct.c_size_t()
        if uclib.uc_hook_add(
            c.u._uch,
            ct.byref(h),
            UC_HOOK_MEM_READ,
            library().trace_ports,
            ct.byref(self),
            IO + 0x86000,
            IO + 0x861BF,
        ):
            raise RuntimeError("PORT observer")
        self.u = c.u
        self.handle = h.value
        self.u._port_trace = self

    def flush(self):
        if self.failed:
            raise RuntimeError("Incomplete PORT trace")
        hits = Counter()
        for j in range(self.used):
            addr, pc, ra, size, count = self.hits[j]
            hits[
                chr(65 + ((addr - IO - 0x86000) // 64)),
                f"{addr & 63:X}",
                size,
                f"{pc & 0xFFFFFF:X}",
                f"{ra & 0xFFFFFFFF:X}",
            ] += count
        self.used = 0
        return hits


def run(job):
    r = configured(job, cat=True, tuner=True)
    m, p = r.m, r.p
    m.adc[5] = p.adc[0] = p.adc[8] = 75
    obs = [Observer(c, code) for c, code in zip((m, p), job[2:])]
    ports = []
    irqs = []
    states = []

    def phase(label, ms, action=None):
        before = [c.irqs.copy() for c in (m, p)]
        end = r.time + ms
        with r.cores(False):
            if action:
                action()
            r.advance(end)
        for name, c, o, old in zip(("M", "P"), (m, p), obs, before):
            prefix = [job[1], name, label]
            for k, n in o.flush().items():
                ports.append([*prefix, *k, n])
            for vector, n in sorted((c.irqs - old).items()):
                irqs.append([*prefix, vector, n])
        states.append(
            [
                job[1],
                label,
                ms,
                hex(m.c.get(IO + 0x81060)),
                hex(p.c.get(IO + 0x81060)),
                m.lines.get(5, 0) >> 1 & 1,
                p.lines.get(5, 0) & 1,
                m.pots[0],
                m.lines.get(6, 0) & 3,
                " ".join(" ".join(m.screen()).replace("~", " ").split())[:88],
            ]
        )

    phase("boot", 3000)
    extra = "--extra" in sys.argv
    if extra:
        ports.clear()
        irqs.clear()
        states.clear()

        def uart():
            for ch in (0, 1):
                r.send(b"\x55", ch, True)
                r.send(b"\x55", ch, False)

        phase("uart", 150, uart)
        r.board.filters.loss = True
        phase("filter_loss", 750, lambda: r.press(3))
        r.board.filters.loss = False
        phase("band_return", 700, lambda: r.press(2))
    else:
        phase("serial", 300, lambda: r.command(128))
    phase("operate2" if extra else "operate", 750, lambda: r.press(13))
    standby = Checkpoint(r)

    def capture():
        for j in range(15):
            for v in (5, 9, 13, 17, 21):
                p.flag(0x81030, 1 << v)
            m.flag(0x81030, 32)
            p.port[3] ^= 4096
            r.advance(r.time + 5)

    if not extra:
        phase("captures", 100, capture)
    standby.restore()
    if not extra:
        phase("input2", 360, lambda: r.setptt(2))
    standby.restore()
    m.adc[:5] = [180, 8, 180, 8, 100]
    p.adc[1:3] = [480, 530 if job[1].endswith(("pk4", "pk5")) else 20]
    phase("key2" if extra else "key", 450, lambda: r.setptt(1))
    keyed = Checkpoint(r)
    if "--peer" in sys.argv:
        ports.clear()
        irqs.clear()
        states.clear()
        keyed.restore()
        r.p.port[0] = r.p.port.get(0, 0) | 16384
        phase("peer_high", 50)
        r.p.port[0] &= ~16384
        phase("peer_low", 1800)
        return ports, irqs, states
    if "--reverse" in sys.argv:
        ports.clear()
        irqs.clear()
        states.clear()
        keyed.restore()
        m.adc[1] = 160
        phase("reverse", 1800)
        return ports, irqs, states
    if extra:
        for name, what in [
            ("drive", "Drive trip"),
            ("swr", "SWR trip"),
            ("rd9", "RD9 low"),
            ("pin_only", "SWR trip"),
            ("reverse_only", ""),
        ]:
            keyed.restore()
            m.adc[1] = 160 if name in ("swr", "reverse_only") else 8
            for suffix, on, ms in [
                ("brief", True, 6),
                ("clear", False, 3),
                ("repeat", True, 4),
                ("recover", False, 650),
            ]:
                if what:
                    (r.board.faults.add if on else r.board.faults.discard)(what)
                phase(name + "_" + suffix, ms)
        return ports, irqs, states
    for label, ms in [
        ("control", 4500),
        ("drive", 1800),
        ("swr", 1800),
        ("combined", 1800),
        ("rd9", 4500),
        ("alarm", 1800),
        ("thermal", 3500),
        ("current", 4500),
        ("loss", 1300),
        ("release", 800),
    ]:
        keyed.restore()
        if label in ("drive", "swr", "combined", "alarm", "rd9"):
            r.board.faults.add(
                dict(
                    drive="Drive trip",
                    swr="SWR trip",
                    combined="SWR trip",
                    alarm="AL high",
                    rd9="RD9 low",
                )[label]
            )
        if label == "combined":
            m.adc[1] = 160
        if label == "thermal":
            m.adc[5] = 320
        if label == "current":
            m.adc[0] = m.adc[2] = 0
            p.adc[2] = 800 if job[1].endswith(("pk4", "pk5")) else 250
        if label == "loss":
            r.link = False
        if label == "release":
            r.setptt(0)
        phase(label, ms)
    return ports, irqs, states


def main():
    os.environ["SPE_FAST"] = "native"
    d = Path(sys.argv[2])
    d.mkdir(parents=True, exist_ok=True)
    names = {
        "port-events": "build cpu phase bank offset bytes pc ra reads",
        "irq-events": "build cpu phase vector services",
        "port-states": "build phase duration_ms IEC0_M IEC0_P RF1 RF0 P0 RG01 LCD",
    }
    from contextlib import ExitStack

    with ExitStack() as stack, ProcessPoolExecutor(5) as pool:
        files = [
            stack.enter_context((d / (n + ".csv")).open("w", newline="")) for n in names
        ]
        writers = [csv.writer(f, lineterminator="\n") for f in files]
        for w, h in zip(writers, names.values()):
            w.writerow(h.split())
        for result in pool.map(run, jobs(Path(sys.argv[1]))):
            for f, w, rows in zip(files, writers, result):
                w.writerows(rows)
                f.flush()


if __name__ == "__main__":
    main()

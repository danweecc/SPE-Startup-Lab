"""Trace original PIC32 register writes without relying on assumed board nets."""

import os, sys, json
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from unicorn import UC_HOOK_MEM_WRITE
from core_matrix import jobs
from rx28 import configured

IO = 0x1F800000


def apply(old, offset, v):
    return (v, old & ~v, old | v, old ^ v)[(offset >> 2) & 3] & 65535


class Trace:
    def __init__(self, c):
        self.c = c
        self.d = [65535] * 7
        self.seen = [0] * 7
        self.inp = [0] * 7
        self.out = [0] * 7
        self.lat = [0] * 7
        self.lo = [0] * 7
        self.hi = [0] * 7
        self.stage = {}
        self.ctrl = {}
        self.enabled = set()
        self.ext_clock = set()
        self.compare = {}
        self.phase = "boot"
        c.u.hook_add(UC_HOOK_MEM_WRITE, self.tap, begin=IO + 0x86000, end=IO + 0x861BF)
        # Control registers, including CLR/SET/INV aliases. Skip FIFO data.
        for base in [
            *range(0x600, 0x1000, 0x200),
            0x7000,
            0x5000,
            0x5200,
            0x5800,
            0x5A00,
            0x6000,
            0x6200,
            0x9000,
            *range(0x2000, 0x2A00, 0x200),
            *range(0x3000, 0x3A00, 0x200),
        ]:
            c.u.hook_add(
                UC_HOOK_MEM_WRITE,
                self.ctrl_write,
                begin=IO + base,
                end=IO + base + (47 if 0x3000 <= base < 0x4000 else 15),
            )

    def ctrl_write(self, u, op, a, size, v, data):
        k = a - IO
        if 0x3000 <= k < 0x4000 and (k & 0x1FF) >= 16:
            self.compare.setdefault(hex(k), set()).add(v & 65535)
            return
        b = k & ~15
        self.ctrl[b] = apply(self.ctrl.get(b, 0), k, v)
        if self.ctrl[b] & 32768:
            self.enabled.add(hex(b))
            if b < 0x1000 and self.ctrl[b] & 2:
                self.ext_clock.add(hex(b))

    def tap(self, u, op, a, size, v, data):
        p, k = divmod(a - IO - 0x86000, 64)
        v = (v & ((1 << (8 * size)) - 1)) << (8 * (k & 3))
        mask = (v if k & 12 else ((1 << (8 * size)) - 1) << (8 * (k & 3))) & 65535
        if k < 16:
            self.d[p] = (self.d[p] & ~mask) | (apply(self.d[p], k, v) & mask)
            self.seen[p] |= mask
            self.inp[p] |= mask & self.d[p]
            self.out[p] |= mask & ~self.d[p]
        elif k < 48:
            self.lat[p] = (self.lat[p] & ~mask) | (apply(self.lat[p], k, v) & mask)
            drive = mask & ~self.d[p] & self.seen[p]
            hi = self.lat[p] & drive
            lo = ~self.lat[p] & drive
            edges = self.stage.setdefault(self.phase, [0] * 7)
            edges[p] |= (self.lo[p] & hi) | (self.hi[p] & lo)
            self.hi[p] |= hi
            self.lo[p] |= lo

    def result(self):
        return dict(
            inp=self.inp,
            out=self.out,
            hi=self.hi,
            lo=self.lo,
            stages=self.stage,
            adc=sorted(k for k, v in self.c.adcounts.items() if v),
            enabled=sorted(self.enabled),
            external=sorted(self.ext_clock),
            compare={k: sorted(v) for k, v in self.compare.items()},
            expanders={hex(k): v.reg[:2] for k, v in self.c.i2c.chips.items()},
        )


def survey(job, trace_class=Trace):
    r = configured(job, tuner=True)
    a, b = trace_class(r.m), trace_class(r.p)

    def go(label, ms, key=None):
        a.phase = b.phase = label
        if key:
            r.press(key, hold=125)
        r.advance(r.time + ms)

    with r.cores(False):
        go("boot", 2100)
        if "Standby" not in "".join(r.m.screen()):
            go("settle", 7400)
        r.command(128)
        go("lcd", 270)
        go("antenna", 500, 4)
        go("band", 550, 3)
        go("operate", 720, 13)
        for side in [1, 2]:
            r.setptt(side)
            go("ptt" + str(side), 350)
            r.setptt(0)
            go("rx" + str(side), 450)
        go("input", 500, 1)
    return dict(name=job[1], id=job[0], M=a.result(), P=b.result())


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w") as f:
        for row in pool.map(survey, jobs(Path(sys.argv[1]))):
            print(json.dumps(row), file=f, flush=True)

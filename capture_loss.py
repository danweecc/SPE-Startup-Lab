"""Track direction writes and tach expiry/reacquisition on both simulated applications."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from unicorn import UC_HOOK_MEM_WRITE

from core_matrix import jobs
from io_survey import apply
from lab import BASE, IO, PC
from rx28 import configured


def run(job):
    r = configured(job, cat=True, tuner=True)
    p, m = r.p, r.m
    regs = [65535, 0, 0]
    log = []

    def track(u, op, a, size, v, data):
        i = (a - IO - 0x86000) // 16
        regs[i] = apply(regs[i], a & 15, v)
        if i == 0 or v & 49152:
            log.append(
                f"{int(r.time)}:{u.reg_read(PC) - BASE:X}:{a & 63:X}={v & 65535:X}"
            )

    p.u.hook_add(UC_HOOK_MEM_WRITE, track, begin=IO + 0x86000, end=IO + 0x8602F)

    def pump(ms, skip):
        for _ in range(ms // 10):
            for i in range(1, 5):
                if i != skip:
                    p.flag(0x81030, 1 << (4 * i + 1))
            r.advance(r.time + 10)

    def reports(t):
        return [
            (time - t, w & 15)
            for _, time, _, w, *_ in r.trace
            if time > t and w >> 26 == 7
        ]

    rows = []
    with r.cores(False):
        m.adc[5] = p.adc[0] = p.adc[8] = 75
        r.advance(3000)
        r.press(13)
        pump(1000, 0)
        m.adc[5] = 210
        pump(2500, 0)
        for i in range(1, 5):
            before = p.irqs.copy()
            start = r.time
            pre = reports(start - 500)[-1][1]
            pump(1200, i)
            loss = reports(start)
            after = p.irqs.copy()
            pump(800, 0)
            recovery = reports(start + 1200)
            rows.append(
                [
                    job[1],
                    i,
                    hex(regs[0]),
                    hex(regs[2]),
                    " ".join(log[:12]),
                    hex(p.c.get(IO + 0x2000 + (i - 1) * 0x200) & 65535),
                    pre,
                    next((t for t, x in loss if x == 15 ^ (1 << (i - 1))), None),
                    loss[-1][1],
                    next((t for t, x in recovery if x == 15), None),
                    recovery[-1][1],
                    after[1 + 4 * i] - before[1 + 4 * i],
                    p.irqs[1 + 4 * i] - after[1 + 4 * i],
                ]
            )
    return rows


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(4) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build IC TRISA LATA writes ICcon before loss_ms lost_mask return_ms recovered_mask missing_irq restored_irq".split()
        )
        for a in pool.map(run, jobs(Path(sys.argv[1]))):
            w.writerows(a)
            f.flush()

"""Record only CPU2 inhibit and CPU1 routing outputs in a matched two-input exercise."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from checkpoint import Checkpoint
from core_matrix import jobs
from rx28 import configured


def trial(job):
    _, n, _, _ = job
    r = configured(job, cat=True, tuner=True)
    m, p = r.m, r.p
    m.adc[5] = p.adc[0] = p.adc[8] = 75
    p.adc[1:3] = [0, 512 if n.endswith(("pk4", "pk5")) else 0]
    with r.cores(False):
        r.advance(2800)
    snap = Checkpoint(r)
    out = []
    for side, suppress in [(1, 0), (2, 0), (1, 1), (2, 1)]:
        snap.restore()
        with r.cores(False):
            if side == 2:
                r.press(1)
            r.advance(3600)
            start = r.time
            prev = None
            count = 0
            for step in range(4500):
                if step == 0:
                    r.press(13)
                if step == 1100:
                    r.setptt(side)
                if step == 1600:
                    p.adc[1] = 500
                if step == 2600:
                    r.setptt(0)
                if step == 3400:
                    r.press(13)
                r.step()
                if p.spi and p.spi[0] >> 26 == 0x30:
                    count += 1
                    if suppress:
                        p.spi[0] = 0
                s = (
                    count,
                    r.ptt,
                    p.adc[1],
                    p.lines.get(1, 0) >> 14 & 3,
                    m.lines.get(6, 0) & 3,
                    m.pots[0],
                    m.lines.get(5, 0) >> 1 & 1,
                    p.lines.get(5, 0) & 1,
                )
                if s != prev:
                    out.append([n, side, suppress, r.time - start, *s])
                    prev = s
    return out


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(7) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build side omit30 ms count30 ptt AN1 RB15_14 RG1_0 P0 RF1 RF0".split()
        )
        for a in pool.map(trial, jobs(Path(sys.argv[1]))):
            w.writerows(a)
            f.flush()

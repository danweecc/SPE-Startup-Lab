"""Feed isolated capture pulses to original peers. Offline only."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from checkpoint import Checkpoint
from core_matrix import jobs
from lab import IO
from rx28 import configured


def run(job):
    r = configured(job, cat=True, tuner=True)
    p, m = r.p, r.m
    rows = []

    def phase(tag, ms, missing=0):
        start = r.time
        first = None
        reports = []
        while r.time < start + ms:
            for j in range(1, 6):
                if j != missing:
                    p.flag(0x81030, 1 << (1 + 4 * j))
            if missing != 6:
                m.flag(0x81030, 1 << 9)
            r.advance(r.time + 10)
            if not first and (r.time - start) % 100 == 0:
                s = " ".join(" ".join(m.screen()).replace("~", " ").split())
                if "WARNING" in s or "ALARM" in s:
                    first = s[:54]
        for _, t, _, v, *_ in r.trace:
            if t > start and v >> 26 == 7 and (not reports or reports[-1][1] != v):
                reports.append((t - start, v))
        rows.append(
            [
                job[1],
                tag,
                ms,
                m.adc[5],
                *[p.c.get(IO + a) & 65535 for a in (0xA20, 0x3020, 0x3220)],
                m.lines.get(6, 0) >> 13 & 1,
                " ".join(f"{t}:{v:08x}" for t, v in reports[:12]),
                first,
            ]
        )

    with r.cores(False):
        m.adc[5] = p.adc[0] = p.adc[8] = 75
        phase("start", 2900)
        r.press(13)
        phase("operate", 1000)
        for v in (105, 135, 160, 190, 210):
            m.adc[5] = v
            phase("up" + str(v), 1200)
    save = Checkpoint(r)
    for j in range(7):
        save.restore()
        with r.cores(False):
            phase("omit" + str(j), 4800, j)
    save.restore()
    with r.cores(False):
        for v in (160, 120, 75):
            m.adc[5] = v
            phase("down" + str(v), 1700)
    return rows


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("build phase duration AN5 PR3 OC1 OC2 RG13 tag07 warning".split())
        for a in pool.map(run, jobs(Path(sys.argv[1]))):
            w.writerows(a)
            f.flush()

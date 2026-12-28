"""Step AN3 only on original 2K application pairs. Disposable offline fixture."""
import csv
import sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from core_matrix import jobs
from rx28 import configured


def run(job):
    r = configured(job, cat=True, tuner=True)
    m, p = r.m, r.p
    rows = []
    with r.cores(False):
        m.adc[5] = p.adc[0] = p.adc[8] = 75
        r.advance(3000)
        r.press(13)
        r.advance(3900)
        r.setptt(1)
        m.adc[:5] = [180, 8, 180, 8, 100]
        r.advance(4500)
        for _ in range(2):
            r.press(12)
            r.advance(r.time + 600)
        for raw in (930, 775, 0, 930):
            p.adc[3] = raw
            start = r.time
            r.advance(start + 950)
            tags = sorted({f"{v:08x}" for _, t, _, v, *_ in r.trace
                           if v >> 26 in (3, 4, 5) and t > start + 500})
            rows.append([job[1], raw, " ".join(tags), m.lines.get(5, 0) & 2,
                         " ".join(" ".join(m.screen()).replace("~", " ").split())])
    return rows


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("build AN3 tags RF1_mask display".split())
        for result in pool.map(run, [j for j in jobs(Path(sys.argv[1])) if j[1].endswith("pk1")]):
            w.writerows(result)
            f.flush()

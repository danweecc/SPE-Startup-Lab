"""Exercise framed timing assumptions with both original processors running."""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from core_matrix import jobs
from framed_link import FramedLink
from rx28 import configured


def replay(job):
    r = configured(job, cat=True, tuner=True)
    rows = []
    with r.cores(False):
        r.advance(3100)
        f = r.frame_model = FramedLink()
        for fault in ("missing", "early", "truncated"):
            r.advance(r.time+80)
            assert f.accepted
            prior = f.relocks
            f.inject(fault)
            for _ in range(500):
                r.step()
                if f.action is None:
                    break
            start = r.time
            assert f.awaiting and not any(r.trace[-1][-2:])
            for _ in range(500):
                r.step()
                if f.relocks > prior:
                    break
            assert f.relocks == prior + 1 and f.last == r.trace[-1][2:4]
            assert all(r.trace[-1][-2:])
            delay = r.time - start
            r.advance(r.time+180)
            rows.append([job[1], fault, delay, r.m.lines.get(5, 0) & 2,
                         sum(t[3] >> 26 == 7 for t in r.trace if t[1] > start and t[-2])])
    return rows


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool, open(sys.argv[2], "w", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow("build fault next_frame_ms RF1_mask tag7".split())
        for rows in pool.map(replay, jobs(Path(sys.argv[1]))):
            out.writerows(rows)
            f.flush()

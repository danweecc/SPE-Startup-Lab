"""Observe a lost release for 5 seconds, then simulate a second PTT cycle."""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from core_matrix import jobs
from rx28 import configured


def run(job):
    r = configured(job, cat=True, tuner=True)
    r.board.schematic = True
    r.io.set(4, True)
    with r.cores(False):
        r.advance(3300)
        r.press(13)
        r.advance(4200)
        r.setptt(1)
        r.m.adc[:5] = [180, 8, 180, 8, 100]
        r.advance(4700)
    start = r.time
    r.reset_cpu(1)
    first = {}
    with r.cores(False):
        for tick in range(12000):
            if tick == 20:
                r.setptt(0)
                r.m.adc[:5] = [0]*5
            if tick == 10000:
                r.setptt(1)
            if tick == 10600:
                r.setptt(0)
            n = r.n
            r.step()
            if n != r.n and r.trace[-1][3] >> 26 == 16:
                first.setdefault("early" if tick < 10000 else "press" if tick < 10600 else "release", r.time-start)
            if r.m.lines.get(5, 0) & 2:
                first.setdefault("inhibit", r.time-start)
    return [job[1], *(first.get(k) for k in ("early","press","release","inhibit")), int(r.board.live)]


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("build first_ptt_before_5s press release first_inhibit live".split())
        w.writerows(pool.map(run, jobs(Path(sys.argv[1]))))

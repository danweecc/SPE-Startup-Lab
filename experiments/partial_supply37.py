"""Single-channel readout stimuli only. No physical supply control."""
import csv
import sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from core_matrix import jobs
from rx28 import configured


def trial(task):
    job, channel = task
    r = configured(job, cat=True, tuner=True)
    m, p = r.m, r.p
    with r.cores(False):
        m.adc[5] = p.adc[0] = p.adc[8] = 75
        p.adc[3:6] = [930, 930, 930]
        r.advance(3000)
        r.press(13)
        r.advance(3900)
        r.setptt(1)
        m.adc[:5] = [180, 8, 180, 8, 100]
        r.advance(4500)
        for _ in range(2):
            r.press(12)
            r.advance(r.time + 600)
        def text():
            return " ".join(" ".join(m.screen()).replace("~", " ").split())
        before = text()
        start = r.time
        p.adc[channel] = 0
        samples = []
        while r.time < start + 1200:
            r.step()
            samples.append(int(bool(m.lines.get(5, 0) & 2)))
        after = text()
        p.adc[channel] = 930
        r.advance(r.time + 1000)
        return [job[1], channel, len(samples), sum(samples), before, after, text()]


if __name__ == "__main__":
    with ProcessPoolExecutor(4) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("build channel samples inhibited before dropped restored".split())
        for row in pool.map(trial, [(j, c) for j in jobs(Path(sys.argv[1]))
                                   if j[1].endswith("pk1") for c in (3, 4, 5)]):
            w.writerow(row)
            f.flush()

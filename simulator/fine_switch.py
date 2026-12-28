"""Repeat the no-CAT transition at a finer dual-PIC32 scheduler interval."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import SimpleNamespace

from core_matrix import jobs
from rx28 import configured


def run(task, observer=None):
    job, us = task
    name = job[1]
    r = configured(job, cat=False, tuner=True)
    m, p = r.m, r.p
    m.adc[5] = p.adc[0] = p.adc[8] = 75
    p.adc[1:3] = [500, 512 if name.endswith(("pk4", "pk5")) else 0]
    with r.cores(False):
        r.advance(2800)
        if "CAT NONE" in " ".join(m.screen()):
            r.advance(9000)
        q = SimpleNamespace(khz=7140, forward=False, drive=False)
        q.update = lambda rig: rig.board.inject(q)
        r.plant = q
        r.board.counter = True
        r.press(13)
        r.advance(r.time + 800)
        r.setptt(1)
        m.adc[:5] = [180, 8, 180, 8, 100]
        r.advance(r.time + 160)
        q.drive = q.forward = True
        q.khz = 14060
        r.advance(r.time + 850)
        q.khz = 7140
        start = r.elapsed
        if observer:
            observer.start(r, job)
        zoom = sys.argv[3:] == ["zoom"]
        r.delta = 18000 if zoom else 36 * us
        rows = []
        while r.elapsed - start < (310000 if zoom else 850000) * 36:
            if zoom and m.i2c.word(32) == 22:
                r.delta = 36 * us
            r.step()
            state = (
                m.lines.get(5, 0) >> 1 & 1,
                m.lines.get(6, 0) & 3,
                m.pots[0],
                m.lines.get(3, 0) >> 6 & 1,
                m.i2c.word(33) >> 7 & 1,
                m.i2c.word(32),
                m.i2c.word(33) & ~128,
                m.i2c.word(34),
            )
            if observer:
                observer.sample(r, (r.elapsed - start) // 36, state)
            if not rows or rows[-1][3:] != state:
                rows.append((name, us, (r.elapsed - start) // 36, *state))
    return rows


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(7) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("build step_us us RF1 alc P0 KIN KOUT x20 x21 x22".split())
        tasks = []
        for j in jobs(Path(sys.argv[1])):
            if sys.argv[3:] == ["zoom"]:
                if j[1].endswith("pk1"):
                    tasks.extend((j, t) for t in (10, 5))
            else:
                tasks.extend(
                    (j, t)
                    for t in ((500, 100, 25, 10) if j[1].endswith("pk1") else (100,))
                )
        for a in pool.map(run, tasks):
            w.writerows(a)
            f.flush()

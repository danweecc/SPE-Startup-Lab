"""Observe falling V PA display and RAM update times in OPERATE receive."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from core_matrix import jobs
from pa_supply import profiles
from rail_feedback import reading, tenths
from rx28 import configured


def run(job):
    r = configured(job, cat=True, tuner=True)
    m, p = r.m, r.p
    info = profiles()[m.spec["sha"]]
    m.adc[5] = p.adc[0] = p.adc[8] = 75
    p.adc[1] = 600
    with r.cores(False):
        r.advance(2800)
        r.press(13)
        r.advance(3450)
        r.press(12)
        r.advance(4750)

        def text():
            return " ".join(" ".join(m.screen()).replace("~", " ").split())

        before = reading(m, info)
        assert f"V PA {before['actual'] / 10:.1f} V" in text()
        expected = tenths(300, before["gain"])
        p.adc[1] = 300
        ram = lcd = None
        for ms in range(50, 6050, 50):
            r.advance(r.time + 50)
            if ram is None and reading(m, info)["actual"] == expected:
                ram = ms
            if f"V PA {expected / 10:.1f} V" in text():
                lcd = ms
                break
        return [job[1], before["actual"], expected, ram, lcd, text()[:55].rstrip()]


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(8) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("build old10 new10 ram_ms LCD_ms display".split())
        for row in pool.map(run, jobs(Path(sys.argv[1]))):
            w.writerow(row)
            f.flush()

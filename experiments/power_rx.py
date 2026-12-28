"""Replay measured 1.3K-FA indications using virtual controls only."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from core_matrix import jobs
from pa_supply import Settings, configure, profiles
from rail_feedback import RX_13, fit, is_13, reading
from rx28 import configured


def run(job):
    r = configured(job, cat=True, tuner=True)
    m, p = r.m, r.p
    info = profiles()[m.spec["sha"]]
    assert is_13(r, info)
    rows = []
    with r.cores(False):
        m.adc[5] = p.adc[0] = p.adc[8] = 75
        r.advance(2800)
        saved = bytes(m.ee)
        volts, codes = fit(RX_13, reading(m, info))
        configure(r.board, Settings(volts, codes))
        assert bytes(m.ee) == saved
        r.press(13)
        r.advance(3550)
        r.press(12)
        for j in range(6):
            if j:
                r.press(11 if j < 5 else 13)
            r.advance(r.time + 3000)
            q = reading(m, info)
            level = r.board.power_index
            expected = 0 if j == 5 else round(10 * RX_13[level])
            lcd = " ".join(" ".join(m.screen()).replace("~", " ").split())
            refreshed = ""
            if j < 5:
                for _ in range(2):
                    r.press(12)
                    r.advance(r.time + 650)
                refreshed = " ".join(" ".join(m.screen()).replace("~", " ").split())
            rows.append(
                [
                    job[1],
                    j,
                    level,
                    m.pots[1],
                    p.lines[5] & 1,
                    m.c.get(info["tx"]) & 255,
                    m.c.get(info["op"]) & 255,
                    q["gain"],
                    q["adc"],
                    expected,
                    q["actual"],
                    lcd,
                    refreshed,
                ]
            )
    return rows


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(6) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build step level P1 RF0 TX OP gain raw expected10 actual10 LCD refreshed".split()
        )
        for a in pool.map(
            run, (j for j in jobs(Path(sys.argv[1])) if j[1].endswith("pk2"))
        ):
            w.writerows(a)
            f.flush()

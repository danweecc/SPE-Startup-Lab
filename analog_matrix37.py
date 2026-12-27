"""Compare isolated virtual exciter responses with stock PA control and a 50 ohm load."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from analog_rf import AnalogRF
from checkpoint import Checkpoint
from core_matrix import jobs
from plant import Drive, Plant
from radio_alc import RadioALC
from rx28 import configured


def run(job):
    r = configured(job, cat=True, tuner=True)
    m, p = r.m, r.p
    port = 2 if "--input2" in sys.argv else 1
    r.board.stuck = (0, 0, 0)
    with r.cores(False):
        m.adc[5] = p.adc[0] = p.adc[8] = 75
        r.advance(3000)
        if port == 2:
            r.press(1)
            r.advance(4000)
        r.press(13)
        r.advance(3850 if port == 1 else 4850)
        start = r.time
    base = Checkpoint(r)
    rows = []
    for mode in ("Open cable", "Connected", "Slow radio"):
        base.restore()
        q = r.plant = Plant(resistance=50)
        from feedback import Dummy

        q.loads.follow = True
        q.loads.profiles = {i: Dummy() for i in range(1, 7)}
        q.drive = Drive(port, 7100, 60, 6, True)
        q.detector = AnalogRF()
        q.radio = RadioALC(mode)
        r.setptt(port)
        with r.cores(False):
            for ms in (50, 250, 900, 1000, 1120):
                r.advance(start + ms)
                rows.append(
                    [
                        job[1],
                        mode,
                        ms,
                        m.pots[0],
                        m.lines.get(6, 0) & 3,
                        round(q.radio.volts, 4),
                        round(q.radio.actual, 3),
                        round(q.forward, 3),
                        *m.adc[:5],
                        m.adc[8],
                        m.lines.get(5, 0) >> 1 & 1,
                        m.screen()[1].strip(),
                    ]
                )
                if ms == 900:
                    q.drive.enabled = False
        r.plant = None
    return rows


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build mode ms P0 RG01 ALC_V drive_W forward_W AN0 AN1 AN2 AN3 AN4 AN8 RF1 LCD".split()
        )
        for rows in pool.map(run, jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()

"""Paired original application, calibrated 25 W standby into a matched load."""

import sys, csv
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from core_matrix import jobs
from rx28 import fixture
from plant import Plant


def trial(job):
    i, name, *_ = job
    r = fixture(job, True, True)
    r.setptt(1)
    r.advance(r.time + 240)
    p = Plant(calibrated=True, resistance=50)
    p.update(r)
    assert p.forward == 25 and not p.clipped
    samples = []
    for drive in (0, 84, 160):
        r.m.adc[4] = drive
        r.advance(r.time + 900)
        line = r.m.screen()[2].strip(" ~")
        samples.append(line)
    return [i, name, r.m.adc[0], p.reference_dw / 10, *samples]


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w", newline="") as out:
        w = csv.writer(out)
        w.writerow("id build adc0 forward_W lcd_0 lcd_84 lcd_160".split())
        for row in pool.map(trial, jobs(Path(sys.argv[1]))):
            w.writerow(row)
            out.flush()

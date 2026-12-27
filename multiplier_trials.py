"""Offline stock pairs only. Change one virtual EEPROM cell before boot."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from checkpoint import Checkpoint
from core_matrix import jobs
from power_pickoff import curves
from rx28 import configured

HEADER = "build cell pct case forward reverse ms mean_dW peak_dW PA_SWR ANT_SWR P0 P1 alc RF0 RF1 first_inhibit_ms meter".split()


def run(job):
    name = job[1]
    two = name.endswith("pk1")
    tau = name.endswith(("pk4", "pk5"))
    c = curves()[name]
    cell = int(c["rf_ee"], 16)
    out = []
    for pct in (80, 120):
        r = configured(job, cat=True, tuner=True)
        m, p = r.m, r.p
        m.ee[cell] = pct
        m.adc[5] = p.adc[0] = p.adc[8] = 75
        p.adc[1:3] = [480, 530 if tau else 20]
        with r.cores(False):
            r.advance(3000)
            r.press(13)
            r.advance(3850)
            r.setptt(1)
            r.advance(4300)
        snap = Checkpoint(r)
        for kind, pd, pr, duration in [
            ("base", 180, 8, 1000),
            ("power", 690, 8, 1600),
            ("near5", 44 if two else 52, 2, 1700),
            ("drive", 180, 8, 1500),
            ("swr", 180, 160, 1500),
            ("near30", 108 if two else 128, 105, 1800),
            ("current", 20 if two else 24, 0, 3700),
            ("zero", 0, 0, 3700),
            ("pin5", 44 if two else 52, 2, 1800),
            ("pin30", 108 if two else 128, 2, 1800),
            ("ratio30", 108 if two else 128, 105, 1800),
            ("pin_high", 180, 8, 1800),
            ("pin5_reverse", 52, 160, 1800),
        ]:
            if kind == "pin5_reverse" and job[0] not in (9, 11):
                continue
            snap.restore()
            m.adc[:5] = [pd, pr, pd, 8 if pd else 0, 100]
            m.adc[8] = 0
            if kind in ("current", "zero"):
                p.adc[2] = 800 if tau else 250
            if kind == "drive":
                r.board.faults.add("Drive trip")
            if kind.startswith("pin") or kind in ("near30", "swr"):
                r.board.faults.add("SWR trip")

            def half(x):
                return int.from_bytes(m.u.mem_read(x, 2), "little")

            start = r.time
            first = None
            with r.cores(False):
                while r.time < start + duration:
                    r.step()
                    dt = r.time - start
                    bias = m.lines.get(5, 0) >> 1 & 1
                    if first is None and bias:
                        first = dt
                    if dt in (250, 900, duration):
                        sw = m.rf["antenna_swr"]
                        out.append(
                            [
                                name,
                                hex(cell),
                                pct,
                                kind,
                                pd,
                                pr,
                                int(dt),
                                half(int(c["pa_result"], 16)),
                                half(int(c["standby_result"], 16)),
                                half(sw + 2),
                                half(sw),
                                *m.pots[:2],
                                m.lines.get(6, 0) & 3,
                                p.lines.get(5, 0) & 1,
                                bias,
                                first,
                                " ".join(m.screen()[1].split()),
                            ]
                        )
    return out


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(8) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(HEADER)
        for rows in pool.map(run, jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()

"""Paired offline RA14 observations. No external devices."""

import csv
import os
import sys
from pathlib import Path

from checkpoint import Checkpoint
from core_matrix import jobs
from rx28 import configured


def run(job):
    r = configured(job, identity=25)
    m = r.m
    m.adc[5] = 75
    r.p.adc[1:3] = [500, 0]
    r.advance(1950)
    r.press(13)
    r.advance(2500)
    r.setptt(1)
    r.advance(2650)
    cp = Checkpoint(r)
    for gap in (0, 1, 2, 3, 5, 10, 20, 35, 36, 39, 40, 41, 50):
        cp.restore()
        r.board.faults.discard("Drive trip")
        t0 = r.time
        first = None
        events = []
        for ms in range(180):
            if 45 <= ms < 45 + gap:
                r.board.faults.discard("Drive trip")
            else:
                r.board.faults.add("Drive trip")
            r.advance(t0 + ms + 1)
            fault = m.c.get(928) & 2
            sample = [
                m.c.get(0x233) & 255,
                m.c.get(0x234) & 65535,
                m.c.get(0x236) & 65535,
            ]
            if ms in (0, 44, 45, 46, 45 + gap):
                events.append(f"{ms + 1}=" + "/".join(map(str, sample)))
            if fault and first is None:
                first = ms + 1
        r.advance(t0 + 600)
        yield [
            job[1],
            gap,
            first,
            " ".join(events),
            "|".join(s.strip(" ~") for s in m.screen() if s.strip(" ~")),
        ]


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    w = csv.writer(sys.stdout, lineterminator="\n")
    w.writerow(["file", "clear_ms", "first_fault_ms", "state_gap_count", "lcd"])
    for j in jobs(Path(sys.argv[1])):
        if j[0] in (29, 31):
            w.writerows(run(j))
            sys.stdout.flush()

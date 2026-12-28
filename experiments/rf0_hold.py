"""Check CPU2 hold times in a virtual June 2026 2K peer. No image changes."""

import csv
import os
import sys
from pathlib import Path

from checkpoint import Checkpoint
from core_matrix import jobs
from rx28 import configured


def test(job):
    r = configured(job, tuner=True)
    p = r.p
    assert job[1] == "08_06_26_A.pk1"

    def advance(ms, code, temp):
        target = r.time + ms
        while r.time < target:
            r.step()
            if p.spi and p.spi[0] >> 26 == 35:
                p.spi[0] = (p.spi[0] & ~0xFF00C0) | (temp << 16) | (code << 6)

    with r.cores(False):
        r.advance(9500)
        r.press(13, hold=125)
        advance(800, 0, 24)
    snap = Checkpoint(r)
    for value in (24, 29, 30, 34, 35, 39, 40, 44, 45, 49, 50, 59, 60, 70):
        snap.restore()
        with r.cores(False):
            advance(450, 3, value)
            r.setptt(1)
            advance(300, 3, value)
            r.setptt(0)
            t = r.time
            while not p.c.get(0x1E8) and r.time - t < 500:
                advance(0.5, 3, value)
            n = p.c.get(0x1E8)
            assert n > 0 and p.c.get(0x214) & 255 == value
            advance(1000, 3, value)
            slope = n - p.c.get(0x1E8)
            high = p.lines[5] & 1
            if value == 24:
                advance(28800, 3, value)
                assert p.lines[5] & 1
                advance(400, 3, value)
                assert p.c.get(0x1E8) == 0 and not p.lines[5] & 1
            else:
                # Test just the countdown boundary, retaining the temperature input.
                p.c.put(0x1E8, 3)
                advance(30, 3, value)
            end = [p.c.get(0x1E8), p.lines[5] & 1]
            advance(400, 3, 39)
            yield [value, n, slope, high, *end, p.lines[5] & 1]


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    job = next(j for j in jobs(Path(sys.argv[1])) if j[1] == "08_06_26_A.pk1")
    with open(sys.argv[2], "w", newline="") as out:
        w = csv.writer(out, lineterminator="\n")
        w.writerow(
            "temperature initial_count delta_1000ms RF0_1s final_count final_RF0 after_39".split()
        )
        for row in test(job):
            print(row, flush=True)
            w.writerow(row)

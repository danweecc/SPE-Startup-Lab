"""Observe original remote qualification and release without host serial access."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from core_matrix import jobs
from fw import dis
from rx28 import configured


def trial(arg):
    job, cat, release = arg
    z = dis(job[2])
    gp = 65536 + int(z[0x102C].split()[-1], 0)
    k = next(k for k, v in z.items() if v == "addiu $a0, $zero, 0x10a")

    def addr(i):
        return gp + int(z[i].split(", ")[1].split("(")[0], 0)

    state, flag = addr(k - 212), addr(k - 176)
    count = int(z[k - 96].split()[-1], 0)
    assert z[k - 96] == z[k - 16]
    r = configured(job, cat=cat, tuner=True)
    b = r.board
    b.mode(True)
    r.io.set(4, True)
    m = r.m
    events = []
    last = (0, 0)
    screen = ""
    release_state = None

    def byte(i):
        return (m.c.get(i & ~3) >> (8 * (i % 4))) & 255

    with r.cores(False):
        while r.time < release + 5600 and b.live:
            if release == 7500 and r.time in (2000, 2500, 4700, 5250):
                r.io.set(4, r.time in (2500, 5250))
            if r.time == release:
                screen = " ".join(" ".join(m.screen()).split())[:32]
                release_state = byte(state)
                r.io.set(4, False)
            r.step()
            now = byte(flag), byte(state)
            if now != last:
                events.append(f"{r.time}:{now[0]}/{now[1]}")
                last = now
    return [
        job[1],
        int(cat),
        release,
        hex(k - 216),
        hex(flag),
        hex(state),
        count,
        release_state,
        " ".join(events),
        screen,
        int(b.live),
        None if b.live else r.time - release,
    ]


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    tasks = list(jobs(Path(sys.argv[1])))
    with ProcessPoolExecutor(6) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build CAT_fixture release_ms routine flag state ticks at_release time_flag_state screen live drop_ms".split()
        )
        for row in pool.map(
            trial,
            [
                (j, cat, t)
                for cat, t in (
                    [(True, 7500)]
                    if "--bounce" in sys.argv
                    else [(False, 6525), (True, 6525), (False, 14525)]
                )
                for j in tasks
            ],
        ):
            w.writerow(row)
            f.flush()

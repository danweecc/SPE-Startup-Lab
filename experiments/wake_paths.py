"""Run local virtual wake and release tests. No host serial access."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from core_matrix import jobs
from rx28 import configured


def run(job):
    r = configured(job, tuner=True)
    b, io = r.board, r.io
    b.mode(True)
    b.off()
    rows = []

    def step(label, ms):
        start = r.time
        cpu = r.m
        n = len(r.m.changes)
        before = bytes(r.m.ee)
        r.advance(start + ms)
        frames = [
            (t - start, (w >> 4) & 1)
            for _, t, _, w, *_ in r.trace
            if t > start and w >> 26 == 7
        ]
        rows.append(
            [
                job[1],
                label,
                "+".join(b.wake_sources),
                *map(int, [b.opto, b.remote, b.live, b.hold]),
                r.p.port.get(6, 0) >> 15 & 1,
                frames[-1][1] if frames else None,
                next((t for t, v in frames if v == b.remote), None),
                len(r.m.changes) - (n if cpu is r.m else 0),
                sum(a != z for a, z in zip(before, r.m.ee)),
                next(
                    (
                        t - start
                        for t, s in b.events
                        if t >= start and s == "ON_ALIM released"
                    ),
                    None,
                ),
            ]
        )

    io.set(2, True)
    step("DTR_only", 80)
    io.set(3, True)
    step("both", 80)
    io.set(2, False)
    step("RTS_only", 4000)
    io.set(4, True)
    step("USB_CAT1", 250)
    io.set(3, False)
    step("CAT1", 600)
    io.set(5, True)
    step("CAT1_CAT2", 250)
    io.set(4, False)
    step("CAT2", 600)
    b.adapter_dtr = True
    io.set(0, False)
    step("CAT2_adapter", 250)
    io.set(5, False)
    step("adapter", 600)
    if "--late" in sys.argv:
        step("settle", 8000)
    b.adapter_dtr = False
    step("last_release", 5500)
    if "--late" in sys.argv:
        return rows
    io.set(0, True)
    b.rs232 = False
    b.off()
    b.on("Front ON")
    step("front", 3400)
    b.off()
    io.kterm()
    step("KTerm", 3800)
    return rows


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(6) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build stage sources opto remote live ON_ALIM RG15 status_bit4 first_match_ms ee_operations changed_bytes drop_ms".split()
        )
        for rows in pool.map(run, jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()
            print(rows[0][0], flush=True)

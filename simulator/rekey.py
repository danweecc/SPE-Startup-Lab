"""Offline rapid PTT release and reassertion with both stock applications."""

import argparse
import csv
import os
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from pathlib import Path

from checkpoint import Checkpoint
from rf_gate import jobs, keyed, state

PINS = "build gap us PTT RF1 KIN KOUT RF0 RA7 L C side filter ant inhibit alc".split()
GAPS = (0, 250, 500, 1000, 2000, 4000, 6000, 10000, 15000, 25000, 30000, 50000, -1)


def scenarios(mode):
    if mode in ("phase", "spi"):
        for offset in range(0, 1000, 100):
            for gap in (100, 250, 500, 1000):
                yield gap, offset, False, 3000 if mode == "spi" else 40000
    elif mode == "link":
        for quiet in (False, True):
            for gap in (500, 15000, 30000):
                yield gap, 0, quiet, 80000
    else:
        for gap in GAPS:
            yield gap, 0, False, 120000


def run(job, mode):
    name = job[1]
    r = keyed(job)
    with r.cores(False):
        r.advance(r.time + 500)
    snap = Checkpoint(r)
    rows = []
    for gap, offset, quiet, end in scenarios(mode):
        snap.restore()
        with r.cores(False):
            r.delta = 360
            for _ in range(offset // 10):
                r.step()
            start = r.elapsed
            mark = r.n
            reports = []
            if quiet:
                r.plant.forward = False
                r.m.adc[:5] = [0] * 5
                r.m.adc[8] = 0
            if gap:
                r.setptt(0)
            old = None
            for t in range(0, end + 1, 10):
                if t:
                    r.step()
                if t == gap and gap > 0:
                    r.setptt(1)
                msg = ""
                if r.n != mark:
                    assert r.n == mark + 1
                    mark = r.n
                    w = r.trace[-1][3]
                    if w >> 26 == 16:
                        msg = str(w & 3)
                        reports.append(f"{t}={msg}")
                if mode == "spi":
                    continue
                s = (
                    r.ptt,
                    *state(r, name.endswith("pk1")),
                    r.p.lines.get(1, 0) >> 14 & 3,
                    r.m.lines.get(6, 0) & 3,
                )
                if s != old or (mode == "link" and msg) or t == end:
                    assert r.elapsed - start == t * 36
                    extra = (
                        [int(quiet), msg]
                        if mode == "link"
                        else [offset]
                        if mode == "phase"
                        else []
                    )
                    rows.append([name, gap, t, *s, *extra])
                    old = s
            if mode == "spi":
                rows.append([name, gap, offset, " ".join(reports)])
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("firmware", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--mode", choices=["base", "phase", "spi", "link"], default="base"
    )
    args = parser.parse_args()
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(8) as pool, args.output.open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            {
                "base": PINS,
                "phase": PINS + ["offset"],
                "link": PINS + ["quiet", "tag16"],
                "spi": ["build", "gap", "offset", "reports"],
            }[args.mode]
        )
        for rows in pool.map(partial(run, mode=args.mode), jobs(args.firmware)):
            w.writerows(rows)
            f.flush()

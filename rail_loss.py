"""Offline matched power failure tests. Keep PTT asserted throughout."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from checkpoint import Checkpoint
from core_matrix import jobs
from pa_supply import profiles
from rx28 import configured


def run(job):
    _, n, *_ = job
    r = configured(job, cat=True, tuner=True)
    m, p = r.m, r.p
    info = profiles()[m.spec["sha"]]
    zero = 512 if n.endswith(("pk4", "pk5")) else 0
    with r.cores(False):
        m.adc[5] = p.adc[0] = p.adc[8] = 75
        p.adc[1:3] = [480, zero + 20]
        r.advance(3000)
        r.press(13)
        r.advance(3800)
        r.setptt(1)
        m.adc[:5] = [180, 8, 180, 8, 100]
        r.advance(4250)
    state = Checkpoint(r)
    rows = []
    cases = ("control", "no_dc", "failed", "no_rf", "dissipation", "heavy", "peer_loss")
    if "--extended" in sys.argv:
        if n not in ("14_10_15_A_15s.pk2", "17_05_11_A.pk1", "16_03_16_A_3s.pk1"):
            return []
        cases = ("dissipation", "failed", "maximum")
    for case in cases:
        state.restore()
        if case in ("no_dc", "failed"):
            p.adc[1:3] = [0, zero]
        if case in ("failed", "no_rf", "dissipation"):
            m.adc[:4] = [0] * 4
        if case in ("heavy", "dissipation"):
            p.adc[2] = zero + 250
        if case == "failed":
            p.port[0] = p.port.get(0, 0) | 16384
        if case == "peer_loss":
            r.link = False
        if case == "maximum":
            p.adc[2] = 1023
            m.adc[:4] = [0] * 4

        def outputs():
            return (
                m.lines[5] >> 1 & 1,
                p.lines[5] & 1,
                m.c.get(info["tx"]) & 255,
                m.c.get(info["op"]) & 255,
            )

        start = r.time
        prev = outputs()
        times = [None] * 4
        edges = []
        with r.cores(False):
            for i in range(1500 if "--extended" in sys.argv else 520):
                r.advance(r.time + 10)
                now = outputs()
                if now != prev:
                    edges.append(
                        str(int(r.time - start)) + ":" + "".join(map(str, now))
                    )
                    for j in range(4):
                        if prev[j] != now[j] and times[j] is None:
                            times[j] = int(r.time - start)
                    prev = now
        msg = [
            (t - start, w & 1023, w >> 16 & 1023)
            for _, t, _, w, *_ in r.trace
            if t > start and w >> 26 == 2
        ]
        rows.append(
            [
                n,
                case,
                *times,
                *prev,
                " ".join(edges[:16]),
                " ".join(" ".join(m.screen()).replace("~", " ").split())[:90],
                len(msg),
                *(msg[-1][1:] if msg else ["", ""]),
            ]
        )
    return rows


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(4) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build case RF1_ms RF0_ms TX_ms OP_ms RF1 RF0 TX OP edges LCD frames V I".split()
        )
        for a in pool.map(
            run,
            (
                j
                for j in jobs(Path(sys.argv[1]))
                if "--extended" not in sys.argv
                or j[1] in ("14_10_15_A_15s.pk2", "17_05_11_A.pk1", "16_03_16_A_3s.pk1")
            ),
        ):
            w.writerows(a)
            f.flush()

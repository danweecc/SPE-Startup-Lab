"""Stock application transitions and STATUS in a virtual bench, without physical devices."""

import csv
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from checkpoint import Checkpoint
from core_matrix import jobs
from pa_supply import profiles
from rail_feedback import reading
from rx28 import configured


def trial(job):
    _, n, _, _ = job
    r = configured(job, cat=True, tuner=True)
    m, p = r.m, r.p
    info = profiles()[m.spec["sha"]]
    m.adc[5] = p.adc[0] = p.adc[8] = 75
    p.adc[1:3] = [500, 512 if n.endswith(("pk4", "pk5")) else 0]
    out = []

    def lcd():
        return " ".join(" ".join(m.screen()).replace("~", " ").split())

    def signals():
        return [
            r.board.power_index,
            *m.pots,
            p.lines.get(6, 0) & 3,
            p.lines.get(5, 0) & 1,
            m.lines.get(5, 0) >> 1 & 1,
            m.lines.get(0, 0) >> 6 & 1,
            m.lines.get(0, 0) >> 7 & 1,
            m.lines.get(6, 0) & 3,
            m.i2c.word(33) >> 7 & 1,
            m.lines.get(3, 0) >> 6 & 1,
            m.pm >> 2 & 1,
        ]

    def phase(tag, ms, key=None, status=False):
        start = r.time
        prev = signals()
        out.append([n, tag, 0, *prev, None, None, None, None])
        if key:
            r.press(key)
        if status:
            m.tx[1].clear()
            r.command(0x90)
        while r.time < start + ms:
            r.step()
            cur = signals()
            if cur != prev:
                out.append([n, tag, r.time - start, *cur, None, None, None, None])
                prev = cur
        text = lcd()
        resp = bytes(m.tx[1]).split(b",") if status else []
        v = resp[13].decode("ascii", "replace").strip() if len(resp) > 14 else ""
        val = re.search(r"V PA\s+([0-9.]+) V", text)
        out.append(
            [
                n,
                tag,
                ms,
                *prev,
                reading(m, info)["actual"],
                v,
                val[1] if val else "",
                text[:52].strip(),
            ]
        )

    with r.cores(False):
        r.advance(2800)
        phase("operate", 850, 13)
        phase("display", 1100, 12)
        for i in range(4):
            phase("rx" + str(i), 650, 11)
        for adc in (500, 503, 500, 501, 600, 300, 0, 500):
            p.adc[1] = adc
            r.advance(r.time + 600)
            phase("status" + str(adc), 180, status=True)
        m.adc[:5] = [180, 8, 180, 8, 100]
        r.setptt(1)
        phase("ptt", 600)
        phase("tx_power", 850, 11)
        r.setptt(0)
        m.adc[:5] = [0] * 5
        phase("release", 800)
        phase("standby", 1000, 13)
        p.adc[1] = 39
        r.advance(r.time + 600)
    snap = Checkpoint(r)
    for kind in ["held", "empty"]:
        snap.restore()
        with r.cores(False):
            if kind == "empty":
                p.adc[1] = 0
            phase(kind, 4900, 10)
            if kind == "held":
                p.adc[1] = 37
                phase("lower", 2400)
    return out


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(7) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build stage ms level P0 P1 RG RF0 RF1 RA6 RA7 ALC KOUT RD6 PM2 V10 status lcd screen".split()
        )
        for a in pool.map(trial, jobs(Path(sys.argv[1]))):
            w.writerows(a)
            f.flush()

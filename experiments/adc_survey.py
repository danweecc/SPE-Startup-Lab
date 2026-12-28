"""Offline ADC requests by application, stage and channel."""

import csv
import os
import statistics
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from unicorn import UC_HOOK_MEM_WRITE

from core_matrix import jobs
from lab import BASE, IO, PC
from rx28 import configured


def trial(job):
    r = configured(job, cat=True, tuner=True)
    m, p = r.m, r.p
    buf = defaultdict(list)
    rows = []

    def attach(c, label):
        def req(u, op, a, size, val, data):
            if val & 2:
                ch = c.c.get(IO + 0x9040) >> 16 & 15
                buf[label, ch, u.reg_read(PC) - BASE].append(r.time)

        c.u.hook_add(UC_HOOK_MEM_WRITE, req, begin=IO + 0x9008, end=IO + 0x900B)

    def measure(stage):
        buf.clear()
        t = r.time
        r.advance(t + 1024)
        msg = [
            (time, w & 1023, (w >> 16) & 1023)
            for _, time, _, w, *_ in r.trace
            if time > t and w >> 26 == 2
        ]

        def when(pair):
            return next((a - t for a, v, i in msg if (v, i) == pair), None)

        for (side, ch, pc), times in sorted(buf.items()):
            gaps = [b - a for a, b in zip(times, times[1:])]
            rows.append(
                [
                    job[1],
                    stage,
                    side,
                    ch,
                    hex(pc),
                    len(times),
                    statistics.median(gaps) if gaps else None,
                    max(gaps, default=None),
                    len(msg),
                    when(tuple(p.adc[1:3])),
                    p.c.get(IO + 0x3020) & 65535,
                    p.c.get(IO + 0x3220) & 65535,
                    m.i2c.word(34),
                    m.lines.get(6, 0) >> 13 & 1,
                    m.lines.get(0, 0) >> 7 & 1,
                    p.lines.get(5, 0) & 1,
                    m.lines.get(5, 0) >> 1 & 1,
                ]
            )

    with r.cores(False):
        r.advance(3000)
        attach(m, "M")
        attach(p, "P")
        m.adc[5] = p.adc[0] = p.adc[8] = 75
        measure("idle")
        r.press(13)
        r.advance(r.time + 900)
        r.setptt(1)
        p.adc[1:3] = [480, 22]
        m.adc[:5] = [180, 8, 180, 8, 100]
        measure("tx")
        r.setptt(0)
        m.adc[:5] = [0] * 5
        m.adc[5] = 160
        measure("warm")
        if "--control" not in sys.argv:
            r.board.faults.add("AL high")
        measure("alarm")
    return rows


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build stage side AN request_PC count median_ms max_ms packets first_pair_ms OC1 OC2 word22 RG13 RA7 RF0 RF1".split()
        )
        for a in pool.map(trial, jobs(Path(sys.argv[1]))):
            w.writerows(a)
            f.flush()

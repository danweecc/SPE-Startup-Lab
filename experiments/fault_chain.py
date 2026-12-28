"""Offline paired stock tests with independent pin, rail, ADC and capture stimuli."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from unicorn import UC_HOOK_MEM_WRITE

from checkpoint import Checkpoint
from core_matrix import jobs
from lab import IO
from port_sweep import Observer
from rx28 import configured


def run(job):
    _, n, _, code = job
    r = configured(job, cat=True, tuner=True)
    m, p = r.m, r.p
    o = Observer(p, code)
    rows = []
    sampled = set()

    def hook(c, side):
        def req(u, op, a, size, val, data):
            if val & 2:
                sampled.add(side + str(c.c.get(IO + 0x9040) >> 16 & 15))

        c.u.hook_add(UC_HOOK_MEM_WRITE, req, begin=IO + 0x9008, end=IO + 0x900B)

    hook(m, "M")
    hook(p, "P")

    def signals():
        return (
            m.lines.get(5, 0) >> 1 & 1,
            p.lines.get(5, 0) & 1,
            m.lines.get(0, 0) >> 7 & 1,
            p.lines.get(6, 0) & 3,
        )

    def screen():
        return " ".join(" ".join(m.screen()).replace("~", " ").split())

    with r.cores(False):
        m.adc[5] = p.adc[0] = p.adc[8] = 75
        r.advance(3000)
        r.press(13)
        r.advance(3800)
        m.adc[:5] = [180, 8, 180, 8, 100]
        p.adc[1:3] = [480, 530 if n.endswith(("pk4", "pk5")) else 20]
        r.setptt(1)
        r.advance(4250)
    save = Checkpoint(r)
    o.flush()
    cases = [("pins" + str(j), "", 0, j) for j in range(4)] + [
        (s + str(j) + "_" + str(v), s, j, v)
        for s in "PM"
        for j in range(16)
        for v in (
            [0, 1023]
            if (s == "P" and j in (0, 1, 2, 8)) or (s == "M" and j in (0, 2, 4, 5))
            else [1023]
        )
    ]
    if "--flags" in sys.argv:
        cases = [("flags" + str(j), "", 0, j) for j in range(4)]
    if "--timing" in sys.argv:
        cases = [
            (k, "", 0, 0)
            for k in ("drive", "swr", "rd9", "peer_low", "peer_high", "rail")
        ]
    for label, side, ch, x in cases:
        save.restore()
        with r.cores(False):
            sampled.clear()
            if side:
                (p if side == "P" else m).adc[ch] = x
            else:
                p.port[0] = (p.port.get(0, 0) & ~49152) | (x << 14)
            if label.startswith("flags"):
                p.flag(0x81030, (0x8000 if x & 1 else 0) | (0x80000 if x & 2 else 0))
            if label == "peer_low":
                p.port[0] |= 16384
                r.advance(r.time + 50)
                p.port[0] &= ~16384
            if label == "peer_high":
                p.port[0] |= 16384
            if label in ("drive", "swr", "rd9"):
                r.board.faults.add(
                    dict(drive="Drive trip", swr="SWR trip", rd9="RD9 low")[label]
                )
            if label == "rail":
                p.adc[1:3] = [0, 512 if n.endswith(("pk4", "pk5")) else 0]
                m.adc[:4] = [0] * 4
                p.port[0] |= 16384
            before = signals()
            prev = before
            start = r.time
            edges = []
            first = None
            duration = 4500 if not side or side == "P" and ch in (0, 1, 2, 8) else 1800
            if "--timing" in sys.argv:
                duration = {
                    "drive": 1800,
                    "swr": 1800,
                    "peer_low": 1800,
                    "peer_high": 1800,
                    "rd9": 4500,
                    "rail": 5200,
                }[label]
            for j in range(duration // 10):
                r.advance(r.time + 10)
                now = signals()
                if prev != now:
                    edges.append(
                        str(int(r.time - start)) + ":" + "".join(map(str, now))
                    )
                    prev = now
                if (
                    not first
                    and j % 10 == 9
                    and any(k in screen() for k in ["WARNING", "ALARM", "PROTECTION"])
                ):
                    first = int(r.time - start)
            msg = [
                (t - start, w & 1023, (w >> 16) & 1023)
                for _, t, _, w, *_ in r.trace
                if t > start and w >> 26 == 2
            ]
            match = next((t for t, v, i in msg if (v, i) == tuple(p.adc[1:3])), None)
            reads = sum(v for k, v in o.flush().items() if k[0] == "A")
            rows.append(
                [
                    n,
                    label,
                    duration,
                    hex(p.pins(0) & 49152),
                    hex(p.c.get(IO + 0x81030) & 0x88000)
                    if label.startswith("flags")
                    else "",
                    hex(p.c.get(IO + 0x81060) & 0x88000),
                    reads,
                    " ".join(sorted(sampled)),
                    match,
                    *before,
                    *now,
                    " ".join(edges[:16]),
                    first,
                    screen()[:90],
                ]
            )
    return rows


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(8) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build case ms RA1514 pending_INT34 INT34 portA_reads requests pair_ms RF1_pre RF0_pre RA7_pre RG_pre RF1 RF0 RA7 RG edges warning_ms LCD".split()
        )
        for a in pool.map(run, jobs(Path(sys.argv[1]))):
            w.writerows(a)
            f.flush()

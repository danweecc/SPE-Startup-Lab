"""Observe virtual RA14 at the active selector with a paused paired rig."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from checkpoint import Checkpoint
from core_matrix import jobs
from hardware_cycles import write
from rx28 import configured


def trial(job):
    i, n, a, _ = job
    source = list(csv.DictReader(Path("evidence/history-guards.csv").read_text().splitlines()))[
        i
    ]
    fault = int(source["fault"], 0)
    pc = int(source["drive"], 0)
    state = (0x8170 + int.from_bytes(a[pc + 12 : pc + 14], "little")) & 65535
    base = state & ~1
    r = configured(job)
    m = r.m
    m.adc[5] = 75
    r.p.adc[1:3] = [500, 512 if n.endswith(("pk4", "pk5")) else 0]
    r.advance(2100)
    if "Standby" not in "".join(m.screen()):
        r.advance(11600)
    r.press(13)
    r.advance(r.time + 550)
    r.setptt(1)
    r.advance(r.time + 150)
    cp = Checkpoint(r)
    t0 = r.time

    def observe(gap):
        cp.restore()
        m = r.m
        r.board.faults.add("Drive trip")
        r.advance(t0 + 1)
        arm = m.c.get(base + 4) & 65535
        r.advance(t0 + 25)
        clear = 0
        if gap:
            r.board.faults.discard("Drive trip")
            r.advance(t0 + 26)
            clear = m.c.get(base + 2) & 65535
            r.advance(t0 + 25 + gap)
            r.board.faults.add("Drive trip")
        r.advance(t0 + 26 + gap)
        remaining = m.c.get(base + 4) & 65535
        first_fault = None
        for tick in range(27 + gap, 29 + gap + arm):
            r.advance(t0 + tick)
            if m.c.get(fault) & 2:
                first_fault = tick
                break
        r.advance(t0 + 28 + gap + arm)
        return {
            "id": i,
            "file": n,
            "clear_ms": gap,
            "armed": arm,
            "gap_timer": clear,
            "resumed_count": remaining,
            "first_fault_ms": first_fault,
            "warning": int("OVERDRIV" in "".join(m.screen())),
            "fault": hex(m.c.get(fault)),
        }

    first = observe(1)
    if first["armed"] not in (80, 100, 200, 1000) or not first["gap_timer"]:
        return [first]
    g = first["gap_timer"]
    return [first, observe(g), observe(g + 1)]


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(5) as pool:
        write(
            Path(sys.argv[2]),
            [r for group in pool.map(trial, jobs(Path(sys.argv[1]))) for r in group],
        )

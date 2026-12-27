"""Matched offline comparison. No physical HAL or transport."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from contextlib import nullcontext
from pathlib import Path
from tempfile import TemporaryDirectory

from build import build
from run import IO, SIM
from settings import create
from unicorn import UC_HOOK_MEM_WRITE
from unified import Unified, new_workspace, transaction

from core_matrix import jobs
from io_survey import apply
from rx28 import configured


def trial(job):
    i, name, *_ = job
    two = name.endswith("pk1")
    with TemporaryDirectory() as td:
        db = Path(td) / "test.db"
        new_workspace(db, i)
        image = bytearray(transaction(db)[2])
        image[1] |= 4
        db = Path(td) / "standby.db"
        create(db, i, bytes(image))
        pair = []
        for stock in (True, False):
            r = configured(job, True, True) if stock else Unified(db, True)
            if stock:
                r.m.ee[:] = image
            m, p = r.m, r.p
            states = {}

            def track(c, off, mask, tag):
                base = IO + off
                states[tag] = (
                    (c.lines.get((off - 0x86020) // 64, 0) & mask) if mask else None
                )

                def write(u, op, a, size, v, _):
                    elapsed = r.time - start
                    if mask:
                        val = apply(states[tag], a - base, v) & mask
                        if val != states[tag]:
                            states[tag] = val
                            events.append(f"{elapsed}:{tag}={int(bool(val))}")
                    elif v >> 26 == 2:
                        feedback.append((elapsed, v & 1023, (v >> 16) & 1023))

                c.u.hook_add(
                    UC_HOOK_MEM_WRITE, write, begin=base, end=base + (15 if mask else 3)
                )

            rows = {}
            with r.cores(False) if stock else nullcontext():
                r.advance(2200 if stock else 100)
                if stock and "Standby" not in "".join(m.screen()):
                    r.advance(r.time + 9600)
                for c in (m, p):
                    if not stock:
                        for k, v in [
                            (950, 0x53504502 if two else 0x53504501),
                            (956, 50),
                            (957, 95),
                            (951, 1),
                        ]:
                            c.c.put(SIM + 4 * k, v)
                track(p, 0x86160, 1, "RF0")
                track(m, 0x86160, 2, "RF1")
                track(m, 0x86020, 128, "RA7")
                track(p, 0x5A20, 0, "adc")
                for phase, ms in [
                    ("idle", 400),
                    ("operate", 900),
                    ("key", 400),
                    ("feedback", 600),
                    ("trip", 1600),
                    ("release", 500),
                ]:
                    events = []
                    feedback = []
                    start = r.time
                    if phase == "operate":
                        r.send(bytes([85, 85, 85, 1, 13, 13]))
                    if phase in ("key", "release"):
                        key = phase == "key"
                        if stock:
                            r.setptt(int(key))
                        else:
                            p.port[5] = 0 if key else 4096
                    if phase == "feedback":
                        p.adc[1:3] = [480, 22]
                    if phase == "trip":
                        if stock:
                            r.board.faults.add("Drive trip")
                        else:
                            m.port[0] &= ~0x4000
                    r.advance(start + ms if stock else ms)
                    match = next(
                        (t for t, v, a in feedback if (v, a) == (480, 22)), None
                    )
                    rows[phase] = [
                        " ".join(events),
                        p.lines.get(5, 0) & 1,
                        m.lines.get(5, 0) >> 1 & 1,
                        m.lines.get(0, 0) >> 7 & 1,
                        len(feedback),
                        match,
                        *(feedback[-1][1:] if feedback else [None, None]),
                    ]
                    if not stock:
                        assert rows[phase][1:3] == [int(not two), 1], (
                            name,
                            phase,
                            rows[phase],
                        )
                        assert m.pots == [50, None if two else 95], (name, m.pots)
                        assert p.i2c.chips[33].reg[20:22] == [50, 95]
                        assert all(c.c.get(SIM + 952 * 4) == 1 for c in (m, p))
                        if phase == "feedback":
                            assert (r.get(33), r.get(34)) == (480, 22)
            pair.append(rows)
    out = []
    for stage, a in pair[0].items():
        b = pair[1][stage]

        def order(x):
            return [s.split(":")[1] for s in x[0].split()]

        out.append(
            [
                name,
                stage,
                *a,
                *b,
                int(order(a) == order(b)),
                int(a[1:4] == b[1:4]),
                int(a[6:] == b[6:] and a[4] and b[4] > 0),
            ]
        )
    return out


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    build(watch=True)
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            ["build", "stage"]
            + [
                s + "_" + k
                for s in ("original", "guest")
                for k in "edges RF0 RF1 RA7 packets match_ms AN1 AN2".split()
            ]
            + ["same_order", "same_end", "same_payload"]
        )
        for rows in pool.map(trial, jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()
            print(rows[0][0], flush=True)

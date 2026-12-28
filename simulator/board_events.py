"""Track stock command bytes and fault/heat response without external I/O."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from checkpoint import Checkpoint
from rf_gate import jobs, keyed, state


def run(job):
    name = job[1]
    r = keyed(job)
    m, p = r.m, r.p
    with r.cores(False):
        r.advance(r.time + 500)
    snap = Checkpoint(r)
    bus = []
    out = []
    for case in (
        "rekey",
        "band",
        "drive",
        "swr",
        "cool",
        "hot",
        "peer0",
        "peer8",
        "loss12",
        "loss34",
    ):
        snap.restore()
        fast = case in ("rekey", "band")
        thermal = case not in ("rekey", "band", "drive", "swr")
        with r.cores(False):
            r.delta = 360 if fast else 18000
            start = r.elapsed
            if fast:
                orig = m.i2c.write

                def write(t, x):
                    a = x[0] >> 1
                    before = m.i2c.word(a)
                    orig(t, x)
                    if 32 <= a <= 34 and len(x) > 2:
                        bus.append(
                            [
                                name,
                                case,
                                (r.elapsed - start) // 36 + 10,
                                a,
                                x[1],
                                len(x) - 3,
                                x[-1],
                                before,
                                m.i2c.word(a),
                            ]
                        )

                m.i2c.write = write
            if case == "band":
                r.plant.khz = 14060
            if case == "rekey":
                r.setptt(0)
            if case == "drive":
                r.board.faults.add("Drive trip")
            if case == "swr":
                m.adc[1] = 160
                r.board.faults.add("SWR trip")
            if case in ("hot", "loss12", "loss34"):
                m.adc[5] = 160
            if case == "peer0":
                p.adc[0] = 160
            if case == "peer8":
                p.adc[8] = 160
            end = (
                50000
                if case == "rekey"
                else 450000
                if fast
                else 3600000
                if thermal
                else 1500000
            )
            old = None
            pr = None
            while r.elapsed - start < end * 36:
                us = (r.elapsed - start) // 36
                if case == "rekey" and us == 500:
                    r.setptt(1)
                if thermal and us % 10000 == 0:
                    for j in range(1, 6):
                        if (case == "loss12" and j <= 2) or (
                            case == "loss34" and j in (3, 4)
                        ):
                            continue
                        p.flag(0x81030, 1 << (1 + 4 * j))
                    m.flag(0x81030, 512)
                r.step()
                us = (r.elapsed - start) // 36
                if (
                    r.trace
                    and r.trace[-1][1] > start / 36000
                    and r.trace[-1][3] >> 26 == 7
                ):
                    pr = r.trace[-1][3] & 31
                if thermal and us % 10000:
                    continue
                pins = (
                    *state(r, name.endswith("pk1")),
                    p.lines.get(1, 0) >> 14 & 3,
                    m.lines.get(6, 0) & 3,
                    m.lines.get(6, 0) >> 13 & 1,
                    p.lines.get(6, 0) >> 13 & 1,
                    p.c.get(0x1F803020) & 65535,
                    p.c.get(0x1F803220) & 65535,
                    pr,
                )
                if old != pins or us == end:
                    out.append([name, case, us, *pins])
                    old = pins
            if fast:
                del m.i2c.write
    return bus, out


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with (
        ProcessPoolExecutor(6) as pool,
        open(sys.argv[2], "w", newline="") as b,
        open(sys.argv[3], "w", newline="") as f,
    ):
        w = csv.writer(b, lineterminator="\n")
        y = csv.writer(f, lineterminator="\n")
        w.writerow("build case us chip register index data before after".split())
        y.writerow(
            "build case us RF1 KIN KOUT RF0 RA7 L C side filter ant inhibit alc M_RG13 P_RG13 OC1 OC2 tach".split()
        )
        for x, z in pool.map(run, jobs(Path(sys.argv[1]))):
            w.writerows(x)
            y.writerows(z)
            b.flush()
            f.flush()

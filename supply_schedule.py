"""Measure original SPI traffic around OPERATE, with and without PTT1."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from struct import iter_unpack

from unicorn import UC_HOOK_CODE
from unicorn.mips_const import UC_MIPS_REG_A0, UC_MIPS_REG_RA

from checkpoint import Checkpoint
from core_matrix import jobs
from rx28 import configured


def sites(a):
    w = [v for (v,) in iter_unpack("<I", a)]
    (i,) = [j for j, x in enumerate(w) if x & 0xFFE0FFFF == 0x3C008C00]
    end = next(j for j in range(i + 1, i + 700) if w[j] & 0xFFE0FFFF == 0x3C008400)
    return 4 * i, 4 * max(j for j in range(i, end) if w[j] >> 26 == 3)


def trial(job):
    _, name, _, _ = job
    r = configured(job, cat=True, tuner=True)
    m, p = r.m, r.p
    m.adc[5] = p.adc[0] = p.adc[8] = 75
    p.adc[1:3] = [0, 512 if name.endswith(("pk4", "pk5")) else 0]
    build, enqueue = sites(job[2])
    hits = []

    def log(u, pc, size, d):
        hits.append(
            (
                r.time,
                pc - 0x9D000000,
                u.reg_read(UC_MIPS_REG_RA),
                u.reg_read(UC_MIPS_REG_A0),
            )
        )

    for address in [build, enqueue]:
        pc = 0x9D000000 + address
        m.u.hook_add(UC_HOOK_CODE, log, begin=pc, end=pc)
    with r.cores(False):
        r.advance(2800)
    snap = Checkpoint(r)
    for_rows = []
    for offset in (0, 31, 67, 103):
        for keyed in (0, 1):
            hits.clear()
            snap.restore()
            with r.cores(False):
                start = 2800 + offset
                r.advance(start)
                r.press(13)
                alc = bias = supply = None
                pins = []

                def sample():
                    state = (
                        p.lines.get(1, 0) >> 14 & 3,
                        m.lines.get(6, 0) & 3,
                        m.pots[0],
                    )
                    if not pins or pins[-1][1:] != state:
                        pins.append((r.time - start, *state))

                sample()
                while r.time < start + 650:
                    r.step()
                    sample()
                    if alc is None and m.lines.get(6, 0) & 3 == 2:
                        alc = r.time
                        if keyed:
                            r.setptt(1)
                    if bias is None and not m.lines.get(5, 0) & 2:
                        bias = r.time
                    if supply is None and p.lines.get(5, 0) & 1 == int(
                        name.endswith("pk1")
                    ):
                        supply = r.time
                wire = [(t, a, b) for _, t, a, b, *_ in r.trace if start - 220 < t]
                ctl = next(
                    t for t, a, b in wire if t >= alc and a >> 26 == 35 and a & 64
                )

                def delta(tag, peer=False):
                    return next(
                        (
                            t - alc
                            for t, a, b in wire
                            if t > alc and (b if peer else a) >> 26 == tag
                        ),
                        None,
                    )

                before = max(
                    (t for t, a, b in wire if t < ctl and a >> 26 == 35), default=None
                )
                hit = next(
                    (
                        (t, pc)
                        for t, pc, _, a in hits
                        if pc == enqueue and a >> 26 == 35 and a & 64 and t >= alc
                    ),
                    None,
                )
                generated = next(
                    (
                        (t, ra)
                        for t, pc, ra, _ in reversed(hits)
                        if hit and pc == build and t <= hit[0]
                    ),
                    None,
                )
                transitions = "|".join(
                    f"{ms}:{inh}:{sel}:{pot}" for ms, inh, sel, pot in pins
                )
                for_rows.append(
                    [
                        name,
                        offset,
                        keyed,
                        transitions,
                        hex(build),
                        hex(enqueue),
                        hex(generated[1] - 0x9D000008) if generated else "",
                        generated[0] - alc if generated else "",
                        hit[0] - alc if hit else "",
                        alc - start,
                        delta(16, True),
                        None if bias is None else bias - alc,
                        ctl - alc,
                        supply - alc,
                        delta(33),
                        delta(34),
                        delta(50),
                        delta(48),
                        ctl - before if before else None,
                        sum(1 for t, a, b in wire if alc < t < ctl),
                        sum(1 for t, a, b in wire if alc < t < ctl and a),
                        ",".join(
                            f"{a >> 26:02x}"
                            for t, a, b in wire
                            if a and ctl <= t <= ctl + 1.5
                        ),
                    ]
                )
    return for_rows


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(7) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build offset keyed pins builder enqueue caller generate_ms queue_ms alc_after_key P16 bias M23_enable RF0 M21 M22 M32 M30 gap23 slots nonzero burst".split()
        )
        for rows in pool.map(trial, jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()

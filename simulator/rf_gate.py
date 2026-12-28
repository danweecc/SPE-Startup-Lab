"""Offline counter replay. Observe committed ADC conversions and stock RAM."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import SimpleNamespace

from unicorn.mips_const import UC_MIPS_REG_GP

from checkpoint import Checkpoint
from core_matrix import jobs
from power_pickoff import curves
from rails_map import dis, fields
from rx28 import configured

HEADER = "build target case us event RF1 KIN KOUT RF0 RA7 L C side filter ant AN0 AN1 AN2 AN3 AN4 AN8 Vset Iset Vspi Ispi age_ms Vraw Iraw V I PA_dW PA_SWR ANT_SWR n0 n1 n2 n3 n4 n8 nv ni".split()


def state(r, large):
    m = r.m
    x, y, z = map(m.i2c.word, (32, 33, 34))
    return (
        m.lines.get(5, 0) >> 1 & 1,
        m.lines.get(3, 0) >> 6 & 1,
        y >> 7 & 1,
        r.p.lines.get(5, 0) & 1,
        m.lines.get(0, 0) >> 7 & 1,
        y & 127,
        x & 1023,
        y >> 8 & 3,
        y >> 10 if large else z,
        x >> 10,
    )


def keyed(job, probe=None):
    i, name, a, _ = job
    r = configured(job, cat=False, tuner=True)
    m, p = r.m, r.p
    zero = 512 if name.endswith(("pk4", "pk5")) else 0
    m.adc[5] = p.adc[0] = p.adc[8] = 75
    p.adc[1:3] = [500, zero + 20]
    if probe:
        probe.setup(job, r)
    with r.cores(False):
        r.advance(2800)
        if "CAT NONE" in " ".join(m.screen()):
            r.advance(9000)
        q = SimpleNamespace(khz=7140, forward=False, drive=False)
        q.update = lambda rig: rig.board.inject(rig.plant)
        r.plant = q
        r.board.counter = True
        r.press(13)
        r.advance(r.time + 800)
        r.setptt(1)
        m.adc[:5] = [180, 8, 180, 8, 100]
        m.adc[8] = 180
        r.advance(r.time + 160)
        q.forward = q.drive = True
        r.delta = 3600
        r.advance(r.time + 700)
    return r


def run(job, settled=False, probe=None, release=False):
    i, name, a, _ = job
    r = keyed(job, probe)
    m, p = r.m, r.p
    zero = 512 if name.endswith(("pk4", "pk5")) else 0
    gp = m.u.reg_read(UC_MIPS_REG_GP) & 65535
    f = fields(dis(a))
    addresses = [gp + f[k] for k in "viVI"] + [
        int(curves()[name]["pa_result"], 16),
        m.rf["antenna_swr"] + 2,
        m.rf["antenna_swr"],
    ]

    def counts():
        return [m.adcounts[j] for j in (0, 1, 2, 3, 4, 8)] + [
            p.adcounts[j] for j in (1, 2)
        ]

    snap = Checkpoint(r)
    rows = []
    if probe:
        assert list(probe.addr)[:7] == addresses
    for freq in (7140,) if release else (7160, 14060):
        for case in (
            ("PTT_live", "PTT_no_count", "PTT_quiet", "PTT_tail")
            if release
            else (
                ("steady", "higher", "idle", "rail_low", "dark", "no_count", "drop30")
                if settled
                else (
                    "held",
                    "quiet",
                    "pa_off",
                    "ant_off",
                    "input_off",
                    "no_peak",
                    "idle_I",
                    "zero_V",
                    "step_RF",
                    "reflected",
                )
            )
        ):
            if probe and case != "held":
                continue
            snap.restore()
            with r.cores(False):
                if case in ("quiet", "pa_off"):
                    m.adc[:2] = [0, 0]
                if case in ("quiet", "ant_off"):
                    m.adc[2:4] = [0, 0]
                if case in ("quiet", "input_off"):
                    m.adc[4] = 0
                if case in ("quiet", "pa_off", "no_peak"):
                    m.adc[8] = 0
                if case == "idle_I":
                    p.adc[2] = zero
                if case == "zero_V":
                    p.adc[1] = 0
                if case == "reflected":
                    m.adc[1] = 160
                if settled:
                    if case == "higher":
                        m.adc[0] = m.adc[2] = m.adc[8] = 260
                        p.adc[1:3] = [575, zero + 50]
                    if case == "idle":
                        p.adc[2] = zero
                    if case == "rail_low":
                        p.adc[1] = 220
                    if case == "dark":
                        m.adc[:5] = [0] * 5
                        m.adc[8] = 0
                    r.advance(r.time + 500)
                    if case == "no_count":
                        r.plant.forward = False
                if release:
                    r.advance(r.time + 500)
                    r.setptt(0)
                    if case in ("PTT_no_count", "PTT_quiet"):
                        r.plant.forward = False
                    if case == "PTT_quiet":
                        m.adc[:5] = [0] * 5
                        m.adc[8] = 0
                start = r.elapsed
                if probe:
                    probe.begin(freq, start)
                base = counts()
                r.plant.khz = freq
                old = None
                for step in range(7001):
                    if step:
                        r.step()
                    if case == "PTT_tail" and step == 300:
                        r.plant.forward = False
                        m.adc[:5] = [0] * 5
                        m.adc[8] = 0
                    if case == "drop30" and step == 300:
                        m.adc[:5] = [0] * 5
                        m.adc[8] = 0
                    s = state(r, name.endswith("pk1"))
                    event = (
                        "start"
                        if old is None
                        else "+".join(
                            k for k, x, y in zip(HEADER[5:15], s, old) if x != y
                        )
                    )
                    if step == 7000:
                        event = event or "end"
                    if not event:
                        continue
                    fb = next(
                        (
                            (w & 1023, w >> 16 & 1023, round(r.time - t, 1))
                            for _, t, _, w, *_ in reversed(r.trace)
                            if w >> 26 == 2
                        ),
                        ("", "", ""),
                    )
                    ram = [
                        int.from_bytes(m.u.mem_read(loc, 2), "little")
                        for loc in addresses
                    ]
                    rows.append(
                        [
                            name,
                            freq,
                            case,
                            (r.elapsed - start) // 36,
                            event,
                            *s,
                            *m.adc[:5],
                            m.adc[8],
                            *p.adc[1:3],
                            *fb,
                            *ram,
                            *[x - y for x, y in zip(counts(), base)],
                        ]
                    )
                    if probe:
                        probe.event(rows[-1])
                    if case == "step_RF" and old and s[0] and not old[0]:
                        m.adc[:5] = [0] * 5
                        m.adc[8] = 0
                    old = s
    return rows


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(7) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(HEADER)
        from functools import partial

        for mode in (
            ("base", "--settled", "--release")
            if "--all" in sys.argv
            else (sys.argv[3] if len(sys.argv) > 3 else "base",)
        ):
            worker = partial(
                run, settled=mode == "--settled", release=mode == "--release"
            )
            for rows in pool.map(worker, jobs(Path(sys.argv[1]))):
                w.writerows(rows)
                f.flush()

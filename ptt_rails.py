"""Offline original application pairs. Replay identical key edges with independent AN1 stimuli."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from checkpoint import Checkpoint
from core_matrix import jobs
from pa_supply import profiles
from rail_feedback import RX_13, reading
from rx28 import configured

FIELDS = "build case ms PTT adc V10 level P0 P1 RG RF0 RF1 RA6 RA7 ALC KOUT RD6 ctl event".split()


def trial(job):
    _, name, _, _ = job
    r = configured(job, cat=True, tuner=True)
    m, p = r.m, r.p
    info = profiles()[m.spec["sha"]]
    m.adc[5] = p.adc[0] = p.adc[8] = 75
    p.adc[1:3] = [0, 512 if name.endswith(("pk4", "pk5")) else 0]
    with r.cores(False):
        r.advance(2800)
    snap = Checkpoint(r)
    rows = []
    level = r.board.power_index
    volts = RX_13 if name.endswith("pk2") else info["volts"]
    target = round(volts[level] / 0.0782)

    def run(case, trigger, ramp, drive=False, change=False, offset=0):
        snap.restore()
        with r.cores(False):
            if offset:
                r.advance(r.time + offset)
            if change:
                r.press(13)
                p.adc[1] = target
                r.advance(r.time + 900)
            start = r.time
            ctl = next(
                (a >> 6 & 3 for _, _, a, *_ in reversed(r.trace) if a >> 26 == 35), None
            )
            prev = None
            edge = keyed = None

            def sample(event=""):
                nonlocal prev, ctl
                if r.trace and r.trace[-1][2] >> 26 == 35:
                    ctl = r.trace[-1][2] >> 6 & 3
                s = (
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
                    ctl,
                )
                if event or s != prev:
                    rows.append(
                        [
                            name,
                            case,
                            r.time - start,
                            r.ptt,
                            p.adc[1],
                            reading(m, info)["actual"],
                            *s,
                            event,
                        ]
                    )
                prev = s

            sample("initial")
            if trigger == "held":
                r.setptt(1)
                r.advance(r.time + 100)
            r.press(11 if change else 13)
            sample("key")
            begin = r.time
            original_p0 = prev[1]
            while r.time - begin < (5500 if case == "longzero" else 1500):
                t = r.time - begin
                if edge is None and (
                    (change and prev[0] != level)
                    or (not change and prev[4] == int(info["two"]))
                ):
                    edge = t
                if edge is not None:
                    v0 = target if change else 0
                    v1 = round(volts[prev[0]] / 0.0782) if change else target
                    p.adc[1] = (
                        round(v0 + (v1 - v0) * min(1, (t - edge) / ramp)) if ramp else 0
                    )
                if keyed is None and (
                    (trigger == "pot" and prev[1] != original_p0)
                    or (trigger == "early" and t == 20)
                    or (trigger == "alc" and prev[8] == 2)
                    or (
                        isinstance(trigger, int)
                        and edge is not None
                        and t >= edge + trigger
                    )
                ):
                    keyed = t
                    r.setptt(1)
                    if drive:
                        m.adc[:5] = [180, 8, 180, 8, 100]
                    sample("assert")
                if t in (250, 500, 1000):
                    sample("check")
                r.step()
                sample()
            sample("held")
            r.setptt(0)
            m.adc[:5] = [0] * 5
            sample("release")
            for _ in range(320):
                r.step()
                sample()
            sample("end")

    if len(sys.argv) > 3 and sys.argv[3] == "extra":
        for offset in (31, 67, 103):
            run("alc" + str(offset), "alc", 600, offset=offset)
        run("longzero", 1, 0, True)
        run("powerPot", "pot", 600, change=True)
        run("early", "early", 600)
        return rows
    for case, trigger, ramp in [
        ("held", "held", 600),
        ("alc", "alc", 600),
        ("fast", 1, 50),
        ("slow", 1, 600),
        ("zero", 1, 0),
        ("mid", 250, 600),
        ("ready", 750, 600),
        ("rf", 1, 600),
        ("power", 1, 600),
    ]:
        run(case, trigger, ramp, case == "rf", case == "power")
    return rows


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(7) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(FIELDS)
        for a in pool.map(trial, jobs(Path(sys.argv[1]))):
            w.writerows(a)
            f.flush()

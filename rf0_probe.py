"""Isolated, paired stock experiments. Independent ADC stimuli. No real hardware."""

import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from checkpoint import Checkpoint
from core_matrix import jobs
from pa_supply import profiles
from rx28 import configured


def run(job):
    driven = "--drive" in sys.argv
    r = configured(job, tuner=True)
    m, p = r.m, r.p
    cfg = profiles()[m.spec["sha"]]
    rows = {}

    def phase(name, duration):
        begin = r.time
        edges = []
        first = None

        def sample():
            v = [
                p.lines.get(5, 0) & 1,
                m.lines.get(5, 0) >> 1 & 1,
                m.lines.get(0, 0) >> 7 & 1,
                m.lines.get(3, 0) >> 6 & 1,
                m.i2c.word(33) >> 7 & 1,
                p.lines.get(6, 0) & 3,
                *m.pots,
                m.lines.get(0, 0) >> 6 & 1,
                m.lines.get(6, 0) >> 13 & 1,
                m.c.get(cfg["op"]) & 255,
                m.c.get(cfg["tx"]) & 255,
            ]
            if not edges or edges[-1][1:] != v:
                edges.append([r.time - begin, *v])

        sample()
        with r.cores(False):
            while r.time < begin + duration:
                r.step()
                sample()
                if not first and (r.time - begin) % 10 == 0:
                    s = " ".join(" ".join(m.screen()).replace("~", " ").split())
                    if "WARNING" in s or "ALARM" in s:
                        first = [r.time - begin, s[:100]]
        rows[name] = {
            "edges": edges,
            "warning": first,
            "lcd": " ".join(" ".join(m.screen()).replace("~", " ").split())[:100],
            "an": p.adc[:3],
            "spi": [
                (t - begin, (a >> 6) & 1, (a >> 4) & 3)
                for _, t, a, *_ in r.trace
                if t > begin and a >> 26 == 0x23
            ],
        }

    with r.cores(False):
        r.advance(2200)
        if "Standby" not in "".join(m.screen()):
            r.advance(9600)
    m.adc[5] = p.adc[0] = p.adc[8] = 75
    phase("standby", 500)
    r.press(13, hold=125)
    phase("operate", 800)
    for i in range(3):
        if i:
            r.press(11, hold=125)
            phase("power" + str(i), 650)
        r.setptt(1)
        phase("key" + str(i), 450)
        if i == 0:
            save = Checkpoint(r)
        r.setptt(0)
        phase("release" + str(i), 500)
    r.press(13, hold=125)
    phase("standby_again", 600)
    for case in [
        "control",
        "Drive trip",
        "SWR trip",
        "AL high",
        "AN1_0",
        "AN1_400",
        "AN1_620",
        "AN1_1023",
        "AN2_1023",
        "AN0_300",
        "AN8_300",
        "temp",
        "link",
    ]:
        if case == "AN1_0" and not driven:
            continue
        save.restore()
        if driven:
            m.adc[:5] = [180, 8, 180, 8, 100]
            p.adc[1:3] = [480, 530 if cfg["taurus"] else 20]
        if case.startswith("AN"):
            j, v = case[2:].split("_")
            p.adc[int(j)] = int(v)
        elif case == "temp":
            m.adc[5] = 300
        elif case == "link":
            r.link = False
        elif case != "control":
            r.board.faults.add(case)
        phase(case, 1800)
    return {"name": job[1], "rows": rows}


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(6) as pool, open(sys.argv[2], "w") as f:
        for row in pool.map(run, jobs(Path(sys.argv[1]))):
            print(json.dumps(row), file=f, flush=True)

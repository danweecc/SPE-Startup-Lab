"""Independent fan setting and RF0 interband trials, synthetic memory only."""

import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import SimpleNamespace

from core_matrix import jobs
from lab import IO
from rx28 import configured


def run(arg):
    job, mode = arg
    r = configured(job, tuner=True)
    m, p = r.m, r.p
    if mode >= 4:
        assert job[1] == "08_06_26_A_V3.pk2"
        m.ee[0x80DC] = (255, 1, 2)[(mode - 4) % 3]
        m.ee[1] = (m.ee[1] & ~32) | (32 if mode >= 7 else 0)
    elif mode in (1, 2):
        m.ee[0x80DC] = mode
        m.ee[1] = (m.ee[1] & ~32) | (32 if mode == 2 else 0)
    q = SimpleNamespace(khz=0, drive=False, forward=False)
    q.update = lambda rig: rig.board.inject(q)
    r.plant = q
    r.board.counter = True
    output = {}

    def step(key, ms, press=None):
        if press:
            r.press(press, hold=125)
        start = r.time
        edges = []
        while r.time < start + ms:
            r.step()
            val = [
                p.lines.get(5, 0) & 1,
                m.lines.get(0, 0) >> 7 & 1,
                m.lines.get(5, 0) >> 1 & 1,
                m.lines.get(6, 0) >> 13 & 1,
                m.lines.get(0, 0) >> 6 & 1,
                m.i2c.word(34),
                m.pots[1],
            ]
            if not edges or edges[-1][1:] != val:
                edges.append([r.time - start, *val])
        tags = []
        for _, t, w, *_ in r.trace:
            if t > start and w >> 26 == 35:
                v = [w >> 6 & 3, w >> 24 & 1]
                if not tags or tags[-1][1:] != v:
                    tags.append([t - start, *v])
        output[key] = [
            edges,
            tags,
            [p.c.get(IO + j) & 65535 for j in (0x3020, 0x3220)],
            m.screen()[-1],
        ]
        if mode >= 4:
            output[key].extend([m.c.get(i) & 255 for i in (0x4DC, 0x3AA)])

    with r.cores(False):
        r.advance(2200)
        if "Standby" not in "".join(m.screen()):
            r.advance(9600)
        m.adc[5] = 75
        if abs(mode) == 3:
            if job[1].endswith("pk4"):
                step("mid", 650, 11)
            step("max" if job[1].endswith("pk4") else "half", 650, 11)
            if mode == -3:
                step("full", 650, 11)
            step("operate", 800, 13)
            r.setptt(1)
            step("ptt", 400)
            for value in (220, 230, 232, 235, 238, 210, 75):
                m.adc[5] = value
                step("sample" + str(value), 1700)
        elif mode:
            step("cool", 1400)
            m.adc[5] = 160
            step("warm", 1500)
            step("operate", 1500, 13)
            m.adc[5] = 75
            step("cool_op", 1600)
            if mode >= 4:
                m.c.put(0x3A8, m.c.get(0x3A8) | 0x10000)
                step("force_cold", 500)
                m.c.put(0x3A8, m.c.get(0x3A8) & ~0xFF0000)
                step("release_cold", 500)
        else:
            step("idle", 400)
            step("operate", 800, 13)
            r.setptt(1)
            step("ptt", 160)
            q.forward = q.drive = True
            m.adc[0] = m.adc[2] = 250
            for f in (14060, 7140, 7160, 14060):
                q.khz = f
                step(str(f) if str(f) not in output else "back", 800)
    return {"name": job[1], "mode": mode, "rows": output}


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w") as f:
        for row in pool.map(
            run,
            [
                (j, mode)
                for mode in (
                    range(4, 10)
                    if "--factor" in sys.argv
                    else (3, -3)
                    if "--taurus" in sys.argv
                    else (0, 1, 2)
                )
                for j in jobs(Path(sys.argv[1]))
                if (mode != -3 or j[1].endswith("pk5"))
                and (mode != 3 or j[1][-1] in "45")
                and (mode < 4 or j[1] == "08_06_26_A_V3.pk2")
            ],
        ):
            print(json.dumps(row), file=f, flush=True)

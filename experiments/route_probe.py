"""Offline matched switching and temperature experiments."""

import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import SimpleNamespace

from core_matrix import jobs
from lab import IO
from radio_alc import RadioALC
from rx28 import configured


def trial(arg):
    job, mode = arg
    r = configured(job, tuner=True)
    m, p = r.m, r.p
    small = not job[1].endswith(".pk1")
    if mode == "ports":
        base = 0x8001 if job[0] == 24 else 0x8100
        for j in range(10 if job[0] == 24 else 11 if not small else 12):
            m.ee[base + j * 2] = 1 + j % (4 if small else 6)
    if mode == "aux2":
        m.ee[0x8044] = m.ee[0x8029]

    for s in range(40, 96):
        a = 0x10400 + s * 3
        m.ee[a : a + 3] = bytes([s, s + 100, 0])
    q = SimpleNamespace(khz=0, forward=False, drive=False)
    q.update = lambda rig: rig.board.inject(q)
    r.plant = q
    r.board.counter = True
    radio = RadioALC("Connected" if mode != "open" else "Open cable")
    results = {}
    stage = None
    changes = []
    for chip in (m, p):

        def watch(t, x, chip=chip, send=chip.i2c.write):
            if len(x) < 3:
                return send(t, x)
            addr = x[0] >> 1
            old = chip.i2c.word(addr)
            send(t, x)
            word = chip.i2c.word(addr)
            if stage and old != word:
                changes.append([round(t / 36000 - start, 4), chip is p, addr, word])

        chip.i2c.write = watch

    def run(name, ms, key=0):
        nonlocal stage, start, changes
        stage = name
        start = r.time
        changes = []
        edges = []
        m.spi1 = []
        if key:
            r.press(key, hold=125)

        def sample():
            a = m.lines.get(0, 0)
            g = m.lines.get(6, 0)
            b = m.i2c.word(33)
            cur = [
                m.i2c.word(34) if small else b >> 10 & 7,
                b >> 7 & 1,
                a >> 7 & 1,
                m.lines.get(5, 0) >> 1 & 1,
                m.lines.get(3, 0) >> 6 & 1,
                g & 3,
                *m.pots,
                a >> 6 & 1,
                g >> 13 & 1,
                g >> 14 & 1,
                p.lines.get(5, 0) & 1,
                p.lines.get(6, 0) & 3,
                p.i2c.word(33),
            ]
            if not edges or edges[-1][1:-1] != cur:
                edges.append([round(r.time - start, 4), *cur, round(radio.actual, 3)])

        sample()
        while r.time - start < ms - 0.00001:
            if q.forward:
                radio.step(r.delta / 36000, 65, 1, m.lines.get(6, 3), m.pots[0])
                m.adc[4] = radio.sample()
            r.step()
            sample()
        results[name] = {
            "tags": sorted(
                {
                    (a >> 1) & 7
                    for _, t, a, *_ in r.trace
                    if t > start and a >> 26 == 0x23
                }
            ),
            "edges": edges,
            "bus": changes,
            "spi": [[round(t - start, 4), pc, v] for t, pc, v in m.spi1],
            "lcd": m.screen()[-1],
            "oc": [p.c.get(IO + k) & 65535 for k in (0x3020, 0x3220)],
        }

    start = 0
    with r.cores(False):
        r.advance(2200)
        if "Standby" not in "".join(m.screen()):
            r.advance(9600)
        run("base", 400)
        if mode == "ports":
            for i in range(12):
                run("b" + str(i), 550, 3)
        elif mode in ("aux", "aux2"):
            run("input2", 800, 1)
            for i in range(12):
                run("b" + str(i), 475, 3)
            run("operate", 800, 13)
            r.setptt(2)
            run("ptt2", 400)
            r.setptt(0)
            run("rx2", 500)
            for i in range(4):
                run("power" + str(i), 600, 11)
        elif mode in ("panel", "reverse"):
            for i in range(13):
                run("b" + str(i), 475, 2 if mode == "reverse" else 3)
            for i in range(4):
                run("level" + str(i), 650, 11)
            for i in range(2):
                run("input" + str(i), 800, 1)
            run("operate", 600, 13)
            r.setptt(1)
            run("ptt", 400)
            r.board.faults.add("Drive trip")
            run("trip", 1300)
            r.setptt(0)
            r.board.faults.clear()
            run("release", 500)
        elif mode == "hotkey":
            if job[1].endswith("pk4"):
                run("level1", 650, 11)
                run("level2", 650, 11)
            m.adc[5] = 160
            run("warm", 2000)
            run("operate", 700, 13)
            r.setptt(1)
            run("ptt", 1400)
            r.setptt(0)
            run("rx", 600)
            m.adc[5] = 231
            run("limit", 2400)
            m.adc[5] = 75
            run("recover", 1800)
        elif mode == "sensors":
            for i, c, j in [(0, p, 0), (8, p, 8), (5, m, 5)]:
                for v in (160, 75):
                    c.adc[j] = v
                    run(f"an{i}_{v}", 1900)
        elif mode == "ramp":
            run("operate", 800, 13)
            for v in [
                75,
                116,
                120,
                125,
                129,
                132,
                135,
                138,
                141,
                148,
                151,
                154,
                160,
                154,
                151,
                148,
                141,
                138,
                135,
                132,
                129,
                125,
                120,
                116,
                108,
                75,
            ]:
                m.adc[5] = v
                run(f"{len(results)}_{v}", 1350)
        elif mode == "heat":
            for v in [75, 90, 105, 120, 135, 150, 160, 150, 135, 120, 105, 90, 75]:
                m.adc[5] = v
                run(f"{len(results)}_{v}", 1200)
        else:
            run("operate", 800, 13)
            r.setptt(1)
            run("ptt", 160)
            q.forward = q.drive = True
            m.adc[0] = m.adc[2] = 250
            for f in (14060, 7140, 7160, 14060):
                if mode == "fine" and f == 7140:
                    r.delta = 1800
                q.khz = f
                run(str(f) if str(f) not in results else "back", 800)
            r.delta = 18000
            q.forward = q.drive = False
            r.setptt(0)
            run("release", 500)
    return {"id": job[0], "name": job[1], "mode": mode, "results": results}


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(6) as pool, open(sys.argv[2], "w") as out:
        for row in pool.map(
            trial, [(j, mode) for mode in sys.argv[3:] for j in jobs(Path(sys.argv[1]))]
        ):
            print(json.dumps(row), file=out, flush=True)

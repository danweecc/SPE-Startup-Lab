"""Offline paired CPU survey. Only virtual inputs, fresh per-run EEPROM."""

import json
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import SimpleNamespace

from unicorn import UC_HOOK_MEM_WRITE

from board_profiles import ENCODED, MODELS
from core_matrix import jobs
from fw import dis
from io_survey import IO, Trace
from lab import PC
from rx28 import configured


def trial(job):
    r = configured(job)
    if not job[1].endswith(".pk1"):
        r.m.ee[0x8100:0x8130] = bytes([0x21, 0]) * 24
    m, p = r.m, r.p
    ts = [Trace(c) for c in (m, p)]
    snapshots = []
    last = {}
    phase = "boot"
    edges = []
    orig = m.i2c.write

    def watch(t, x):
        orig(t, x)
        if len(x) >= 3 and x[0] >> 1 in (32, 33, 34):
            dev = x[0] >> 1
            word = m.i2c.word(dev)
            if word != last.get(dev):
                edges.append([phase, round(t / 36000, 1), dev, word])
                last[dev] = word

    m.i2c.write = watch
    pwm = []

    def oc(u, op, a, size, v, data):
        if not pwm or pwm[-1][2] != v:
            pwm.append([phase, r.time, v, hex(u.reg_read(PC) - 0x9D000000)])

    p.u.hook_add(UC_HOOK_MEM_WRITE, oc, begin=IO + 0x3220, end=IO + 0x3223)

    def go(name, ms, k=None):
        nonlocal phase
        phase = name
        for t in ts:
            t.phase = name
            t.hi = [0] * 7
            t.lo = [0] * 7
        if k:
            r.press(k, hold=125)
        r.advance(r.time + ms)
        s = m.screen()
        if name.startswith("band"):
            f = r.board.filters
            band = re.search(r"(\d+)\s*m", s[-1])[1]
            assert r.board.profile["model"] == MODELS[job[1][-3:]]
            assert tuple(m.i2c.chips[33].reg[:2]) == (0, r.board.profile["dir_b"])
            selected = ENCODED[f.command - 1] if f.valid and f.command else f.band
            assert selected and band in selected.split("/"), (
                job[1],
                name,
                band,
                selected,
            )
        pins = [[t.hi, t.lo] for t in ts]
        snapshots.append(
            {
                "stage": name,
                "time": r.time,
                "lcd": s[-1],
                "top": s[0],
                "words": [m.i2c.word(j) for j in (32, 33, 34)],
                "oc": [p.c.get(IO + j) & 65535 for j in (0x3020, 0x3220)],
                "pins": pins,
            }
        )

    with r.cores(False):
        go("boot", 2100)
        if "Standby" not in "".join(m.screen()):
            go("settle", 7400)
        go("baseline", 500)
        for i in range(13):
            go("band" + str(i), 475, 3)
        for i, k in enumerate([4, 4, 1, 1, 11, 11, 11, 9, 9, 13]):
            go(
                (
                    "antA",
                    "antB",
                    "in2",
                    "in1",
                    "powerA",
                    "powerB",
                    "powerC",
                    "tune",
                    "cancel",
                    "operate",
                )[i],
                1150 if k == 4 else 550,
                k,
            )
        r.setptt(1)
        go("ptt", 400)
        r.setptt(0)
        go("rx", 500)
        go("standby", 500, 13)
        for name, chip, idx, v in [
            ("cool", m, 5, 75),
            ("hotM", m, 5, 160),
            ("coolM", m, 5, 75),
            ("hotP0", p, 0, 160),
            ("coolP0", p, 0, 75),
            ("hotP8", p, 8, 160),
            ("coolP8", p, 8, 75),
        ]:
            chip.adc[idx] = v
            go(name, 1500)
        go("op2", 650, 13)
        r.setptt(1)
        go("key2", 350)
        r.board.faults.add("Drive trip")
        go("fault", 1600)
        r.setptt(0)
        r.board.faults.clear()
        go("release", 550)
    z = configured(job, tuner=True)
    with z.cores(False):
        z.advance(2200)
        if "Standby" not in "".join(z.m.screen()):
            z.advance(9600)
        ctrl = [z.p.c.get(IO + j) & 65535 for j in (0x3000, 0x3200, 0xA20)]
        q = z.plant = SimpleNamespace(khz=7140, forward=True, drive=True)
        q.update = lambda rig: rig.board.inject(q)
        z.board.counter = True
        z.press(9)
        z.advance(z.time + 500)
        z.m.adc[:4] = [122, 41, 122, 37]
        changes = []
        bands = []
        bus = z.m.i2c
        send = bus.write

        def record(t, x):
            send(t, x)
            if len(x) < 3:
                return
            for values, v in [
                (changes, (bus.word(32) & 255, bus.word(33) & 0x37F)),
                (bands, bus.word(34)),
            ]:
                if not values or values[-1] != v:
                    values.append(v)

        bus.write = record
        z.setptt(1)
        z.advance(z.time + 1550)
    code = dis(job[3])
    setters = []
    for address in ("0x3020(", "0x3220("):
        stores = [pc for pc, s in code.items() if s.startswith("sw ") and address in s]
        if not stores:
            continue
        pc = stores[0]
        calls = [k for k, v in code.items() if v == f"jal {0xD000000 + pc - 84:#x}"]
        setters.append(
            {"store": pc, "calls": calls, "delay": [code[k + 4] for k in calls]}
        )
    tach = [
        (pc, v)
        for pc, v in code.items()
        if 0x1800 < pc < 0x1D00 and v.startswith("lhu ") and v.endswith("($gp)")
    ]
    return {
        "tach": tach,
        "setters": setters,
        "ctrl": ctrl,
        "atu": len(changes),
        "bands": bands,
        "id": job[0],
        "name": job[1],
        "snap": snapshots,
        "pwm": pwm,
        "edges": edges,
    }


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(6) as pool, open(sys.argv[2], "w") as f:
        for result in pool.map(trial, jobs(Path(sys.argv[1]))):
            print(json.dumps(result), file=f, flush=True)

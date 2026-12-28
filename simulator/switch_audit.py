"""Original paired firmware, synthetic memory and counter inputs, offline only."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import SimpleNamespace

from checkpoint import Checkpoint
from core_matrix import jobs
from rx28 import configured


def capture(job, zoom=False, antenna=False, observer=None, variant=None):
    i, name, *_ = job
    out = []

    def phase(tag, duration, key=None):
        if key:
            r.press(key)
        start = r.elapsed
        old = None
        while r.elapsed - start < duration * 36000:
            r.step()
            s = (
                m.lines.get(5, 0) >> 1 & 1,
                m.lines.get(3, 0) >> 6 & 1,
                m.i2c.word(33) >> 7 & 1,
                m.i2c.word(32),
                m.i2c.word(33) & ~128,
                m.i2c.word(34),
                r.ptt,
            )
            if observer:
                s += observer(r)
            if s != old:
                out.append([name, group, tag, (r.elapsed - origin) // 36, *s])
                old = s

    def tx(v):
        r.setptt(int(v))
        m.adc[:5] = [180, 8, 180, 8, 100] if v else [0] * 5

    for cat in (True,) if antenna else (False,) if zoom else (False, True):
        r = configured(job, cat=cat, tuner=True)
        m, p = r.m, r.p
        if variant == "bypass":
            m.ee[0x8100:0x8128] = bytes([9,0])*20
        if variant == "same":
            m.ee[0x104B7:0x104BA] = m.ee[0x104B4:0x104B7]
        if variant == "zero":
            m.ee[0x104B4:0x104BA] = bytes(6)
        m.adc[5] = p.adc[0] = p.adc[8] = 75
        p.adc[1:3] = [500, 512 if name.endswith(("pk4", "pk5")) else 0]
        if cat:
            base = 0x8001 if i == 24 else 0x8100
            m.ee[base : base + 40] = bytes([0x21, 3 if i == 26 else 0]) * 20
        with r.cores(False):
            r.advance(12500 if cat and i == 26 else 5500 if cat and i == 27 else 2800)
            if "CAT NONE" in " ".join(m.screen()):
                r.advance(9000)
        snap = Checkpoint(r)
        if not cat:
            group = "counter"
            with r.cores(False):
                q = SimpleNamespace(khz=7140, forward=False, drive=False)
                q.update = lambda rig: rig.board.inject(q)
                r.plant = q
                r.board.counter = True
                origin = r.elapsed
                phase("operate", 800, None if variant == "standby" else 13)
                tx(True)
                phase("key", 160)
                q.drive = q.forward = True
                r.delta = 360 if zoom and not variant else 3600
                for tag, f, ms in [
                    ("lock", 7140, 700),
                    ("adjacent", 7160, 600),
                    ("reverse", 7140, 600),
                    ("up", 14060, 700),
                    ("down", 7140, 700),
                    ("short", 7160, 160),
                    ("return", 7140, 800),
                ]:
                    if zoom and tag == "reverse":
                        return out
                    q.khz = f
                    phase(tag, ms)
                tx(False)
                q.drive = q.forward = False
                phase("release", 400)
            continue
        if antenna:
            with r.cores(False):
                r.press(13)
                r.advance(r.time + 850)
            op = Checkpoint(r)
            for delay in range(30, 67, 2):
                group = "delay" + str(delay)
                op.restore()
                with r.cores(False):
                    origin = r.elapsed
                    r.delta = 360
                    phase("press", delay, 4)
                    tx(True)
                    phase("key", 100)
            return out
        group = "manual"
        with r.cores(False):
            origin = r.elapsed
            for k in [17] + [16] * (2 if i in (9, 11, 24, 26, 27) else 3) + [17]:
                phase("menu", 430, k)
            if "MANUAL" in " ".join(m.screen()):
                for k in [6, 8, 5, 7]:
                    phase("rx" + str(k), 350, k)
                tx(True)
                phase("key", 250)
                for k in [6, 8, 5, 7]:
                    phase("tx" + str(k), 350, k)
                tx(False)
                phase("release", 400)
            else:
                phase("unreached", 1)
        snap.restore()
        with r.cores(False):
            r.press(13)
            r.advance(r.time + 850)
        op = Checkpoint(r)
        for group, key in [
            ("antenna", 4),
            ("band", 3),
            ("input", 1),
            ("power", 11),
            ("ant36", 4),
            ("ant42", 4),
            ("band36", 3),
        ]:
            op.restore()
            with r.cores(False):
                origin = r.elapsed
                r.delta = 3600
                phase(
                    "press",
                    36 if group.endswith("36") else 42 if group.endswith("42") else 100,
                    key,
                )
                tx(True)
                phase("early", 350 if group[-1].isdigit() else 650)
                if group[-1].isdigit():
                    continue
                phase("held", 550, key)
                tx(False)
                phase("release", 450)
    return out


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(7) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("build group phase us RF1 KIN KOUT x20 x21 x22 ptt".split())
        from functools import partial

        for rows in pool.map(
            partial(capture, zoom="zoom" in sys.argv, antenna="antenna" in sys.argv),
            jobs(Path(sys.argv[1])),
        ):
            w.writerows(rows)
            f.flush()

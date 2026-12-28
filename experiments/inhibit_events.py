"""Original dual-core command changes, independent of the optional PA model."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import SimpleNamespace

from checkpoint import Checkpoint
from core_matrix import jobs
from rx28 import configured


def trial(job):
    i, name, *_ = job
    out = []

    def setup(cat=True, tune=False, so=False):
        nonlocal r, m, p
        r = configured(job, cat=cat, tuner=tune)
        m, p = r.m, r.p
        m.adc[5] = p.adc[0] = p.adc[8] = 75
        p.adc[1:3] = [500, 512 if name.endswith(("pk4", "pk5")) else 0]
        if so:
            for k in (0x3E, 0x40):
                m.ee[k] = 1
            for k in (
                0x42,
                0x44,
                0xB1 if i == 5 else 0xAE if name.endswith("pk1") else 0xB2,
            ):
                m.ee[k] = 0
            if not name.endswith("pk1"):
                m.ee[0xB3] = 0
        with r.cores(False):
            r.advance(2800)
            if "CAT NONE" in " ".join(m.screen()):
                r.advance(9000)

    def phase(label, duration, key=None):
        t = r.time
        prev = None
        count = 0
        if key:
            r.press(key)
        while r.time < t + duration:
            r.step()
            if p.spi and p.spi[0] >> 26 == 48:
                count += 1
            s = (
                r.ptt,
                p.lines.get(1, 0) >> 14 & 3,
                m.lines.get(6, 0) & 3,
                m.lines.get(5, 0) >> 1 & 1,
                p.lines.get(5, 0) & 1,
                m.lines.get(0, 0) >> 7 & 1,
                m.lines.get(3, 0) >> 6 & 1,
                m.i2c.word(33) >> 7 & 1,
                m.i2c.decode()["ant_mask"],
                m.i2c.word(32),
                m.i2c.word(33) & ~128,
                m.i2c.word(34),
                count,
            )
            if sys.argv[3:4] == ["rf"]:
                s += (m.pots[0], m.lines.get(3, 0) >> 7 & 1)
            if s != prev or r.time == t + duration:
                out.append([name, label, r.time - t, *s])
                prev = s

    def plant():
        q = SimpleNamespace(khz=7140, forward=False, drive=False)
        q.update = lambda rig: rig.board.inject(q)
        r.plant = q
        r.board.counter = True
        return q

    def tx(on):
        r.setptt(1 if on else 0)
        m.adc[:5] = [180, 8, 180, 8, 100] if on else [0] * 5

    r = m = p = None
    if len(sys.argv) > 3 and sys.argv[3] == "extra":
        setup(True, True)
        with r.cores(False):
            phase("op", 850, 13)
        base = Checkpoint(r)
        for label in ("tune_op", "input", "power", "arm_fault"):
            base.restore()
            with r.cores(False):
                if label == "tune_op":
                    q = plant()
                    phase("tune_arm", 550, 9)
                    q.forward = q.drive = True
                    r.setptt(1)
                    m.adc[:4] = [122, 41, 122, 37]
                    phase("tune_rf", 1600)
                    q.forward = q.drive = False
                    tx(False)
                    phase("tune_loss", 900)
                elif label == "input":
                    phase("select", 750, 1)
                    r.setptt(2)
                    phase("ptt2", 600)
                    phase("select_tx", 550, 1)
                    r.setptt(0)
                    phase("release", 600)
                elif label == "power":
                    phase("power", 800, 11)
                    r.setptt(1)
                    phase("power_on", 500)
                    phase("power_tx", 750, 11)
                else:
                    r.board.faults.add("Drive trip")
                    phase("trip_rx", 450)
                    tx(True)
                    phase("trip_tx", 1500)
        return out
    if len(sys.argv) > 3 and sys.argv[3] == "checks":
        setup(True, True)
        with r.cores(False):
            phase("op", 850, 13)
        base = Checkpoint(r)
        for label in ("Drive trip", "SWR trip", "link", "handover"):
            base.restore()
            with r.cores(False):
                tx(True)
                phase(label + "_start", 600)
                if label == "handover":
                    r.setptt(3)
                    phase("both", 350)
                    r.setptt(2)
                    phase("second", 650)
                else:
                    if label == "link":
                        r.link = False
                    else:
                        r.board.faults.add(label)
                    phase(label, 1650)
                    r.board.faults.clear()
                    r.link = True
                    phase(label + "_restored", 450)
                tx(False)
                phase(label + "_end", 350)
        if i in (12, 13, 32, 33):
            for side in (1, 2):
                base.restore()
                with r.cores(False):
                    if side == 2:
                        phase("select2", 800, 1)
                    r.setptt(side)
                    phase("pre" + str(side), 300)
                    for _ in range(50):
                        if p.spi and p.spi[0] == 0:
                            break
                        r.step()
                    else:
                        raise RuntimeError("no idle slot")
                    p.spi[0] = 0xC0000000
                    phase("replay" + str(side), 150)
        return out
    setup()
    with r.cores(False):
        phase("operate", 700, 13)
    snap = Checkpoint(r)
    for event in ("ant", "SWR trip", "Drive trip", "link", "handover", "band"):
        snap.restore()
        with r.cores(False):
            if event == "ant":
                phase("ant_rx", 600, 4)
            if event == "band":
                phase("band_rx", 700, 3)
            tx(True)
            phase(event + "_ptt", 270)
            if event == "ant":
                phase("ant_tx", 650, 4)
            elif event == "band":
                phase("band_tx", 700, 3)
            elif event == "handover":
                r.setptt(3)
                phase("both", 300)
                r.setptt(2)
                phase("ptt2", 450)
            else:
                if event == "link":
                    r.link = False
                else:
                    r.board.faults.add(event)
                phase(event, 1300)
                r.board.faults.clear()
                r.link = True
                phase(event + "_clear", 500)
            tx(False)
            phase(event + "_rx_end", 350)
    setup(False, True)
    with r.cores(False):
        q = plant()
        phase("counter_op", 800, 13)
        tx(True)
        phase("counter_ptt", 160)
        q.forward = q.drive = True
        for f in (14060, 7140, 7160):
            q.khz = f
            phase(str(f), 850)
        tx(False)
        q.forward = q.drive = False
        phase("counter_end", 300)
    setup(True, True)
    with r.cores(False):
        q = plant()
        phase("arm", 500, 9)
        q.forward = q.drive = True
        r.setptt(1)
        m.adc[:4] = [122, 41, 122, 37]
        phase("tune", 1550)
        q.forward = q.drive = False
        tx(False)
        phase("tune_end", 650)
    if sys.argv[3:4] == ["rf"]:
        return out
    if i not in (9, 11, 24, 26, 27):
        setup(so=True)
        with r.cores(False):
            phase("so_op", 700, 13)
            for v in (1, 3, 2, 0):
                r.setptt(v)
                phase("so" + str(v), 350)
            phase("so_input", 650, 1)
            r.setptt(2)
            phase("so_selected2", 450)
    return out


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(7) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build phase ms ptt inhibit alc RF1 RF0 RA7 KIN KOUT ant x20 x21 x22 M30".split() + (["P0", "RD7"] if sys.argv[3:4] == ["rf"] else [])
        )
        for a in pool.map(trial, jobs(Path(sys.argv[1]))):
            w.writerows(a)
            f.flush()

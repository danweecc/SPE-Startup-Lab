"""Offline CPU2 restart, with CPU1 left running and inputs changed."""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from core_matrix import jobs
from rx28 import configured


def trial(args):
    job, event = args
    r = configured(job, cat=True, tuner=True)
    r.board.schematic = True
    r.io.set(4, True)
    with r.cores(False):
        r.advance(3300)
        r.press(13)
        r.advance(4200)
        if not event.startswith("CAT-RX"):
            r.setptt(1)
            r.m.adc[:5] = [180, 8, 180, 8, 100]
        r.advance(4700)
    m = r.m
    inhibited = lambda: int(bool(m.lines.get(5, 0) & 2))
    prior = inhibited()
    start = r.time
    if not event.endswith("control"):
        r.reset_cpu(1)
    first = {}
    power = r.board.power_index
    with r.cores(False):
        for step in range(5000 if event.startswith(("CAT","power")) else 3000):
            if step == 20:
                if event in ("release", "control"):
                    r.setptt(0)
                    r.io.set(4, False)
                    m.adc[:5] = [0]*5
                elif event.removesuffix("-control") in ("Drive trip", "SWR trip", "AL high"):
                    r.board.faults.add(event.removesuffix("-control"))
                elif event.startswith("power"):
                    r.press(11)
            if event.startswith("CAT") and step in (100, 2400):
                r.send(bytes.fromhex("fefe00a4000000251400fd"), 1, True)
            n = r.n
            r.step()
            dt = r.time - start
            if n != r.n:
                w = r.trace[-1][3]
                first.setdefault("clock", dt)
                first.setdefault(w >> 26, dt)
                if w >> 26 == 5 and w & 0x1ffff == 14250:
                    first.setdefault("cat", dt)
            if inhibited():
                first.setdefault("rf1", dt)
            if r.remote_status()[3] == 0:
                first.setdefault("remote", dt)
            if step == 1399:
                mid = [inhibited(), r.remote_status()[3], r.board.power_index]
    assert r.m is m
    return [job[1], event, prior, power, *mid, *(first.get(k) for k in
            ("clock", 16, 7, 2, 5, "cat", "rf1", "remote")), inhibited(), r.board.power_index]


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("build event initial_inhibit initial_power inhibit700 remote700 power700 clock ptt health pa freq cat14250 inhibit remote_low final_inhibit final_power".split())
        for row in pool.map(trial, [(j, e) for j in jobs(Path(sys.argv[1])) for e in
                                   (sys.argv[3:] or ("control", "release", "held", "Drive trip", "SWR trip", "AL high", "power", "CAT", "power-control", "CAT-control", "CAT-RX", "CAT-RX-control",
                                    "Drive trip-control", "SWR trip-control", "AL high-control"))]):
            w.writerow(row)
            f.flush()

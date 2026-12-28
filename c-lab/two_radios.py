"""Two independent synthetic Icom sources and stock SET/SAVE verification."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from cat_compare import response
from settings import edit_image
from switch_study import rig

from core_matrix import jobs


def trial(job, *, image_only=False, enabled=None):
    i, n, *_ = job
    if enabled is None:
        enabled = sys.argv[3:] != ["off"]
    r = rig(job)
    cfg = dict(
        radio="ICOM",
        baud=9600,
    )
    r.m.ee[:] = edit_image(i, bytes(r.m.ee), {"cat1": cfg, "cat2": cfg})[0]

    def boot():
        r.m.adc[5] = r.p.adc[0] = r.p.adc[8] = 75
        r.p.adc[1:3] = [500, 512 if n.endswith(("pk4", "pk5")) else 0]
        r.advance(2800)
        if "Standby" not in " ".join(r.m.screen()):
            key(13)
            r.advance(r.time + 650)

    def key(k):
        r.press(k, hold=75)
        r.advance(r.time + 200)

    def focus():
        return " ".join(
            "".join(
                chr(v + 32) for v, l in zip(r.m.lcd[3200:3440], r.m.lcd) if l == 5
            ).split()
        )

    def menu():
        key(17)
        for _ in range(18):
            if focus() == "CONFIG":
                break
            if focus() == "EXIT":
                return False
            key(16)
        else:
            return False
        key(17)
        for _ in range(9):
            if "SO2R" in focus():
                return True
            if focus() == "SAVE":
                break
            key(16)
        return False

    original = bytes(r.m.ee)
    boot()
    if not menu():
        if image_only:
            return 'absent', original
        return [[n, "absent"]]
    if ("[ ]" in focus()) == enabled:
        key(17)
    for _ in range(12):
        if focus() == "SAVE":
            break
        key(16)
    else:
        return [[n, "no_save"]]
    key(17)
    r.advance(r.time + 1300)
    image = bytes(r.m.ee)
    r = rig(job)
    r.m.ee[:] = image
    boot()
    if (
        not menu()
        or ("[ ]" in focus()) == enabled
        or any(ord(c) > 127 for c in focus()) != enabled
    ):
        return [[n, "not_checked"]]
    if image_only:
        return "on" if enabled else "off", image
    r = rig(job)
    r.m.ee[:] = image
    rows = []
    boot()

    def phase(label, ptt, w1, w2, ms=500):
        r.setptt(ptt)
        start = r.time
        changes = []
        while r.time - start < ms:
            if (r.time - start) % 150 == 0:
                for idx, f in enumerate((14060, 7140)):
                    r.send(response("ICOM", f), 1 - idx, True)
            m = r.m
            side = (m.lines.get(3, 0) >> 7) & 1
            use = (w1, w2)[side]
            m.adc[:5] = (
                [180, 8, 180, 8, round(1023 * (use / 242) ** 0.5)] if use else [0] * 5
            )
            r.step()
            obs = (
                r.p.lines.get(1, 0) >> 14 & 3,
                m.lines.get(6, 0) & 3,
                side,
                m.lines.get(5, 0) >> 1 & 1,
            )
            if not changes or obs != changes[-1][1:]:
                changes.append((r.time - start, *obs))
        freq = [m.c.get(addr + 8) for addr in m.rf["freq"]]
        rows.append(
            [
                n,
                "checked" if enabled else "unchecked",
                image[62],
                label,
                ptt,
                w1,
                w2,
                *freq,
                "|".join(":".join(map(str, x)) for x in changes),
            ]
        )

    phase("receive", 0, 0, 0, 850)
    key(13)
    phase("operate", 0, 0, 0)
    phase("first", 1, 8, 0)
    phase("both", 3, 8, 5)
    phase("second", 2, 0, 5)
    phase("release", 0, 0, 0)
    key(1)
    phase("input", 0, 0, 0)
    phase("selected2", 2, 0, 5)
    return rows


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(7) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build verify byte62 phase ptt drive1 drive2 cache1 cache2 edges".split()
        )
        for a in pool.map(trial, jobs(Path(sys.argv[1]))):
            w.writerows(row + [""] * (10 - len(row)) for row in a)
            f.flush()

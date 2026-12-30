"""Paired stock and AUTO normal operation replay on disposable EEPROM."""

import os

os.environ["SPE_FAST"] = "native"
os.environ["SPE_LCD_MODULE"] = "LT-24064A1-603"
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys
import argparse
import csv
from autonomous import Pair
from auto_board import board
from flash import catalog, load
from fidelity_run import ROOT, resolve
from rx28 import configured
from cat_compare import response

# First align stock (boots in Operate on this image) with AUTO (Standby).
# Press ANT and exercise a full PWR cycle plus one more step so that
# input 1 and input 2 end up at distinguishable power settings.
STEPS = [
    7140,
    4,
    11,
    11,
    11,
    11,
    11,
    1,
    14200,
    1,
    13,
    "key",
    "release",
    13,
    17,
    12,
    14,
    12,
]


def stock_fixture(i):
    row = catalog()[i]
    name = row["name"]
    r = configured((i, name, *load(resolve(row, [ROOT / "firmware"]))), True, False)
    m, p = r.m, r.p
    m.ee[:] = board(i).fixture()
    m.adc[5] = p.adc[0] = p.adc[8] = 75
    p.adc[1:3] = [500, 512 if name.endswith(("pk4", "pk5")) else 0]
    return r


def stock(i, op_wait=400):
    r = stock_fixture(i)
    m = r.m
    result = []
    with r.cores(False):
        r.advance(2800)
        if "CAT NONE" in " ".join(m.screen()):
            r.advance(r.time + 9000)
        r.press(13, hold=75)
        r.advance(r.time + 450)
        frequencies = [7140, 7140]
        for k in STEPS:
            if isinstance(k, str):
                r.setptt(int(k == "key"))
            elif k > 100:
                frequencies[int(k == 14200)] = k
            else:
                r.press(k, hold=75)
            for side, f in enumerate(frequencies):
                r.send(response("ICOM", f), 1 - side, True)
            edge = ""
            if k == "key":
                start = r.time
                for tick in range(1, 2001):
                    r.advance(start + tick / 2)
                    if not m.lines[5] & 2:
                        edge = r.time - start
                        break
                assert edge != "", (i, "no stock RF1")
                r.advance(start + 1000)
            else:
                r.advance(r.time + (op_wait if k == 13 else 400))

            result.append(
                [
                    k,
                    edge,
                    m.screen()[-1],
                    m.screen()[0],
                    m.lines.get(5, 0) >> 1 & 1,
                    (m.i2c.word(33) >> 7 & 1) | ((m.lines.get(3, 0) >> 6 & 1) << 1),
                ]
            )
    return result


def timing(job):
    i, delay = job
    rows = stock(i, delay)
    return [i, board(i).name, delay, next(row[1] for row in rows if row[0] == "key")]


def auto(i):
    r = Pair(i, graphics=True, cold=True, journal=True, rf_pickup=True)
    r.advance(360)
    start = bytes(r.m.ee)
    frequencies = [7140, 7140]
    result = []
    for k in STEPS:
        if isinstance(k, str):
            r.p.port[5] = 0 if k == "key" else 4096
        elif k > 100:
            frequencies[int(k == 14200)] = k
        else:
            r.key(k)
        for side, f in enumerate(frequencies):
            r.p.rx[1 - side].extend(response("ICOM", f))
        if k == 13:
            r.advance(40)
            level = r.get(960)
            volts = ((300, 350, 480), (360, 441, 503), (320, 380, 480))[
                min(2, r.family - 1)
            ]
            r.p.adc[1] = round(volts[level - 1] / 0.782) if level else 0
        edge = ""
        if k == "key":
            for tick in range(1, 341):
                r.advance(1)
                if not r.m.lines[5] & 2:
                    edge = tick / 2
                    break
            assert edge != "", (i, "no AUTO RF1")
            r.advance(340 - tick)
        else:
            r.advance(340)
        d = r.m.report()
        level = (("HALF", "FULL") if i == 25 else ("LOW", "MID", "MAX"))[r.get(118)]
        result.append(
            [
                1 + r.get(41),
                d["band"],
                d["antenna"],
                level,
                r.get(110),
                r.m.lines[5] >> 1 & 1,
                r.contacts(),
                d["fault"],
                edge,
            ]
        )
    image = bytes(r.m.ee)
    changes = [
        a
        for a, (x, y) in enumerate(zip(start, image))
        if x != y and not 0xC000 <= a < 0xE900
    ]
    b = Pair(i, graphics=False, cold=True, journal=True, restart=image, rf_pickup=True)
    b.advance(360)
    # Exercise panel-only band selection before any CAT traffic.
    for k, band in [(3, 2), (3, 4 if board(i).bands == 10 else 3), (2, 2), (13, 2)]:
        b.key(k)
        b.advance(250)
        assert (
            b.m.report()["band"] == band
            and not b.contacts()
            and not b.get(960)
            and not b.get(992)
        ), (i, k, b.m.report())
    for k, label in [(14, "ICOM"), (14, "9600"), (12, None)]:
        b.key(k)
        b.advance(80)
        if label:
            assert all(label in line for line in b.m.screen()[1:3]), (i, b.m.screen())
    b.p.rx[1].extend(response("ICOM", 7140))
    b.advance(330)
    return (
        result,
        changes,
        [
            b.m.report()["antenna"],
            b.get(110),
            b.contacts(),
            b.m.report()["fault"],
            bytes(b.m.ee) == image,
        ],
    )


def run(i):
    original = stock(i)
    replacement, changes, boot = auto(i)
    assert changes == [0x8006 if board(i).bands == 10 else 0x8105], (i, changes)
    assert boot == [2, 1, 0, 0, True], (i, boot)
    rows = []
    for j, ((k, stock_edge, row, title, b, c), sample) in enumerate(
        zip(original, replacement, strict=True)
    ):
        side, band, ant, power, mode, bias, contacts, fault, auto_edge = sample
        expected = [1] * 10 + [2, 3, 2, 1, 8, 1, 8, 1]
        assert (
            mode == expected[j]
            and not fault
            and contacts == c
            and bias == int(k != "key")
        ), (i, j, sample, row)
        diff = []
        if "SETUP" in title or "CAT SETTING" in title:
            if mode != 8:
                diff.append("menu_exit")
            elif k == 14 and "SETUP" in title:
                diff.append("menu_retained")
        else:
            fields = row.replace(" ", "").split("~")
            assert (
                fields[:3] == [str(side), {4: "40m", 6: "20m"}[band], str(ant)]
                and power in fields
            ), (i, j, sample, row)
        assert bias == b, (i, j, "RF1", bias, b)
        if k == "key" and stock_edge > 400:
            diff.append("late_stock_RF1")
        rows.append(
            [
                i,
                board(i).name,
                j,
                k,
                stock_edge,
                row.strip(),
                title.strip(),
                b,
                c,
                *sample,
                hex(changes[0]),
                *boot,
                " ".join(diff),
            ]
        )
    print(i, [row[-1] for row in rows if row[-1]], flush=True)
    return rows


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    parser.add_argument("--workers", type=int, default=6)
    parser.add_argument("--profile", type=int, choices=range(37))
    parser.add_argument(
        "--timing",
        action="store_true",
        help="Sweep stock OP-to-PTT delay on three outliers and one control",
    )
    args = parser.parse_args()
    ids = range(37) if args.profile is None else [args.profile]
    args.csv.parent.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(args.workers) as pool, args.csv.open("w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        if args.timing:
            w.writerow(["profile", "name", "op_wait_ms", "rf1_ms"])
            waits = [200, 400, 480, 500, 520, 550, 600, 650, 700, 750, 800, 1400]
            profiles = [0, 20, 29, 31] if args.profile is None else ids
            w.writerows(pool.map(timing, [(i, t) for i in profiles for t in waits]))
            sys.exit(0)
        w.writerow(
            "id name step action stock_edge_ms stock_row stock_title stock_RF1 stock_contacts input band antenna power mode RF1 contacts fault auto_edge_ms changed_byte boot_ant boot_mode boot_contacts boot_fault unchanged difference".split()
        )
        for rows in pool.map(run, ids):
            w.writerows(rows)
            f.flush()

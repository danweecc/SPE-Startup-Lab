"""Replay original processor CAT setup and direct CPU2 input handling."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from april_radio import run
from radio_matrix import Receiver, choices, frame, jobs

from april_link import probe


def reverse(j, side, arg):
    row = next(r for r in choices(j[0]) if r["radio"] == "ICOM")
    r = Receiver(j, True, row, side)
    r.words[side] = (r.words[side] & ~255) | arg
    r.advance(2350)
    vals = []
    for src, khz in [(148, 18120), (164, 21200)]:
        packet = bytearray(frame(row, khz))
        packet[2:5] = bytes((224, src, 3))
        vals.append(r.advance(350, packet))
    return vals


def scan(j):
    i, n = j[:2]
    cap = next(r["civ_max"] for r in choices(i) if r["radio"] == "ICOM")
    rows = []
    for arg in (255, 164):
        link = probe(j, arg)
        for side in (0, 1):
            _, _, _, wire, *values = run(j, side, arg)
            rows.append(
                [
                    i,
                    n,
                    cap,
                    side + 1,
                    hex(arg),
                    link[2],
                    link[3 + side],
                    link[5 + side],
                    wire,
                    *values,
                    *reverse(j, side, arg),
                ]
            )
    return rows


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(4) as pool, open(sys.argv[2], "x", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            [
                "id",
                "file",
                "menu_max",
                "input",
                "seed",
                "ee_after",
                "paired_spi",
                "paired_poll",
                "direct_poll",
                "broadcast_A4",
                "broadcast_94",
                "reply_A4",
                "reply_94",
                "first_94",
                "second_A4",
            ]
        )
        for rows in pool.map(scan, jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()

"""Compare replacement CPU1 settings with original CPU1 on disposable synthetic images."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from settings import build, defaults, edit_image, guest, serial_words, table

from core_matrix import jobs
from rx28 import configured


def measure(j):
    i = j[0]
    cases = [("ICOM", "ICOM"), ("YAESU", "TEN-TEC"), ("KENWOOD", "ELECRAFT")]
    if any(int(r["civ_max"]) for r in table("cat-choices.csv", i)):
        cases.append(("ICOM", "KENWOOD"))
    for a, b in cases:
        patch = {}
        for side, name in enumerate((a, b), 1):
            row = next(
                r
                for r in table("cat-choices.csv", i)
                if r["radio"] == name
                and r["baud_index_offset"]
                and r["model_code"] != "0"
                and (name != "KENWOOD" or a == "ICOM" or r["bit7"] != "1")
            )
            req = {
                "radio": name,
                "model": row["model"],
                "option": row["option"],
                "baud": 9600 if a == b else 19200 * side,
            }
            if name == "ICOM" and a != b:
                req["civ"] = 75
            patch["cat" + str(side)] = req
        data, _ = edit_image(i, defaults(i), patch)
        got = serial_words(guest(i, data), i)
        stock = configured(j, cat=True)
        stock.m.ee[0x8029:0x805F] = data[0x8029:0x805F]
        stock.m.ee[0x80E4:0x80E6] = data[0x80E4:0x80E6]
        with stock.cores():
            stock.advance(2100)
        ref = {
            t[2] >> 26: t[2] & 0xFFFFFF for t in stock.trace if t[2] >> 26 in (33, 34)
        }
        for k, name in enumerate((a, b)):
            yield (
                i,
                j[1],
                k + 1,
                name,
                hex(ref[33 + k]),
                hex(got[k]),
                ref[33 + k] == got[k],
            )


def collect(j):
    return list(measure(j))


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    build(watch=True)
    with ProcessPoolExecutor(6) as pool, Path(sys.argv[2]).open("x", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(["id", "file", "input", "radio", "original", "replacement", "match"])
        for rows in pool.map(collect, jobs(Path(sys.argv[1]))):
            w.writerows(rows)

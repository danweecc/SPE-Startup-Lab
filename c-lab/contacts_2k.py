"""2K reference contact groups, nominal inserted-shunt replay only."""

import csv
import sys
from itertools import groupby
from contact_replay import replay


def board(k):
    if k == "INPUT":
        return "input K1+K2"
    if k == "KIN":
        return "input K3"
    if k == "K_OUT":
        return "filter K15"
    if k.startswith("F"):
        n = 2 * int(k[1:]) + 1
        return f"filter K{n}+K{n + 1}"
    if k.startswith("L"):
        return f"ATU K{[7, 2, 3, 4, 5, 6, 1][int(k[1:])]}"
    for prefix, base in [("ANT", 18), ("C", 8), ("SIDE", 24)]:
        if k.startswith(prefix):
            return f"ATU K{base + int(k[len(prefix) :])}"
    raise ValueError(k)


def report(f):
    for name, rows in groupby(csv.DictReader(f), lambda x: x["build"]):
        if not name.endswith("pk1"):
            continue
        for name, phase, zero, e in replay((name, list(rows)), detailed=True):

            def at(k):
                return e[k] - zero if e.get(k) is not None else ""

            yield [
                name,
                phase,
                at("ms"),
                e["contact"],
                board(e["contact"]),
                e["level"],
                at("settled"),
                at("first_overlap"),
                round(e["command_w"], 4),
                round(e["peak_w"], 4),
            ]


if __name__ == "__main__":
    with open(sys.argv[1]) as f, open(sys.argv[2], "w", newline="") as out:
        w = csv.writer(out, lineterminator="\n")
        w.writerow(
            "build phase command_ms line group level settled_ms overlap_ms command_W peak_W".split()
        )
        w.writerows(report(f))

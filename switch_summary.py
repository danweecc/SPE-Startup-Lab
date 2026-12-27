"""Summarise the first adjacent recall and antenna/PTT sweep per build."""

import csv
import sys
from itertools import groupby
from pathlib import Path

from switch_report import changed


def classify(rows, lines):
    edges = [
        (int(r["us"]), r["RF1"]) for p, r in zip(rows, rows[1:]) if p["RF1"] != r["RF1"]
    ]
    commands = [r for p, r in zip(rows, rows[1:]) if lines.intersection(changed(p, r))]
    if not commands:
        return "no command", "", "", ""
    r = commands[-1]
    t = int(r["us"])
    if r["RF1"] == "0":
        previous = [x for x, b in edges if x <= t and b == "0"]
        if previous:
            return "low before write", t, previous[-1], previous[-1] - t
        return "low at entry", t, "", ""
    later = [x for x, b in edges if x > t and b == "0"]
    return (
        ("restored after", t, later[0], later[0] - t)
        if later
        else ("no later restore", t, "", "")
    )


def summary(d):
    with (d / "subband.csv").open() as f:
        for n, g in groupby(csv.DictReader(f), lambda x: x["build"]):
            a = [r for r in g if r["phase"] == "adjacent"]
            yield [n, "adjacent", *classify(a, {"C", "L"})]
    with (d / "ant-sweep.csv").open() as f:
        for (n, key), g in groupby(
            csv.DictReader(f), lambda x: (x["build"], x["group"])
        ):
            yield [n, key, *classify(list(g), {"antenna"})]


if __name__ == "__main__":
    with open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("build case status last_command_us rf1_low_us signed_gap_us".split())
        w.writerows(summary(Path("hardware/rf-study")))

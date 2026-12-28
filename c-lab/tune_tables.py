"""Compile measured admission limits and decoded firmware ranges into virtual CPU1."""

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "evidence"


def read(name):
    with (ROOT / name).open() as f:
        yield from csv.DictReader(f)


def tables():
    names = {}
    spans = [[] for _ in range(37)]
    for file in ["atu-ranges-29.csv", "atu-ranges-extra.csv"]:
        for r in read(file):
            if r["status"] == "special":
                continue
            i = int(r["id"])
            names[r["file"]] = i
            row = tuple(
                int(r[key])
                for key in ("low", "high", "hold_low", "hold_high", "selector")
            )
            if not all(0 <= x <= 65535 for x in row) or row[4] > 275:
                raise ValueError(r)
            spans[i].append(row)
    guards = {}
    for r in read("admission-37.csv"):
        key = names[r["build"]], int(r["identity"])
        v = int(r["limit"])
        if v not in (350, 500) or guards.setdefault(key, v) != v:
            raise ValueError(r)
    if not all(spans) or len(guards) != 100:
        raise ValueError("incomplete tuner data")
    return spans, guards


def generate_tune(path):
    spans, guards = tables()
    unique = list(dict.fromkeys(map(tuple, spans)))
    with path.open("w") as o:
        for i, ranges in enumerate(unique):
            print("static const struct span range%d[]={" % i, file=o)
            for row in ranges:
                print("{%d,%d,%d,%d,%d}," % row, file=o)
            print("};", file=o)
        print("static const struct table sets[]={", file=o)
        for rows in spans:
            print("{range%d,%d}," % (unique.index(tuple(rows)), len(rows)), file=o)
        print("};\nstatic const struct guard limits[]={", file=o)
        for (i, h), value in guards.items():
            print("{%d,%d,%d}," % (i, h, value), file=o)
        print("};", file=o)

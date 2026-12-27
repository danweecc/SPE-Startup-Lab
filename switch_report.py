"""Measure GPIO command gaps. No assumptions about real relay travel."""

import csv
import sys
from itertools import groupby
from pathlib import Path


def changed(p, r):
    for k, mask, label in [
        ("KIN", 1, "KIN"),
        ("KOUT", 1, "KOUT"),
        ("x20", 1023, "C"),
        ("x20", 64512, "antenna"),
        ("x21", 127, "L"),
        ("x21", 768, "side"),
        ("x21", 64512, "upper21"),
        ("x22", 65535, "x22"),
    ]:
        if (int(p[k]) ^ int(r[k])) & mask:
            yield label


def events(source, group, rows):
    last = {}
    p = None
    for r in rows:
        t = int(r["us"]) if "us" in r else round(float(r["ms"]) * 1000)
        if p:
            for k in changed(p, r):
                last[k] = t
                if p["RF1"] == r["RF1"] == "0":
                    yield [
                        r["build"],
                        source,
                        group,
                        r["phase"],
                        t,
                        "low during command",
                        k,
                        0,
                    ]
            if p["RF1"] == "1" and r["RF1"] == "0":
                for k in list(last) or ["unknown"]:
                    yield [
                        r["build"],
                        source,
                        group,
                        r["phase"],
                        t,
                        "restore",
                        k,
                        t - last[k] if k in last else "",
                    ]
                last.clear()
        p = r


def report(root):
    for name, path in [
        ("audit", root / "rf-study/switch-raw.csv"),
        ("fine", root / "rf-study/fine.csv"),
    ] + [
        (n, root / "inhibit-study" / (n + ".csv"))
        for n in ("routes", "checks", "extra")
    ]:
        with path.open() as f:
            for (build, g), rows in groupby(
                csv.DictReader(f),
                lambda r: (
                    r["build"],
                    r.get("group", r.get("step_us", r.get("phase"))),
                ),
            ):
                if name == "fine":
                    rows = [dict(r, phase="interband") for r in rows]
                yield from events(name, g, rows)


if __name__ == "__main__":
    with open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("build source group phase us event line gap_us".split())
        w.writerows(report(Path("hardware")))

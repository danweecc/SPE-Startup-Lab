"""Live replacement guest temperature tracking without changing bands."""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

from peer_trials import Unified, catalog, new_workspace, uart

STUDY = Path(__file__).resolve().parents[1] / "hardware/p0-study"


def trial(i):
    name = catalog()[i]["name"]
    with (STUDY / "stock.csv").open() as f:
        stock = {int(r["level"]): r for r in csv.DictReader(f) if r["file"] == name}
    with TemporaryDirectory() as td:
        path = Path(td) / "lab"
        new_workspace(path, i)
        r = Unified(path, strict=True)
        initial = bytes(r.m.ee)
        r.frequency(7100)
        r.advance(120)
        seen = set()
        for j in range(len(stock)):
            if j:
                uart(r, 11)
                r.advance(25)
            level = r.get(118)
            row = stock[level]
            changes = dict(tuple(map(int, p.split("="))) for p in row["steps"].split())
            for raw in [30, *[round(t / 0.322) for t in range(20, 37)], 150, 75]:
                r.m.adc[5] = raw
                r.advance(10)
                t = (raw * 322 + 555) // 1000
                sub = changes[max(k for k in changes if k <= t)]
                expected = int(row["base"]) - sub
                assert r.m.pots[0] == expected, (name, level, t, r.m.pots, expected)
                assert not r.m.report()["permit"] and not r.p.report()["permit"]
                seen.add((level, t))
        assert len(seen) == 19 * len(stock)
        assert bytes(r.m.ee) == initial and not r.p.changes
        return [name, len(stock), 20 * len(stock), len(seen)]


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("build levels comparisons unique_level_temperatures".split())
        w.writerows(pool.map(trial, range(len(catalog()))))

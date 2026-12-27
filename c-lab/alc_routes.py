"""Read-only stock interband replay. No RF or CAT hardware."""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import groupby

from alc_micro import Loop, passive
from contact_replay import decode
from rf_path import Fixture, PathModel


def trial(rows, ratios=None):
    name = rows[0]["build"]
    phases = {k: list(v) for k, v in groupby(rows, lambda r: r["phase"])}
    data = phases["7140"]
    events = {round(float(x["ms"]) * 1000): decode(x) for x in data}
    row0 = decode(phases["14060"][-1])
    out = []
    for watts, delay in [(8, 500), (65, 500), (65, 15000)]:
        m = Loop(10, delay)
        m.drive = watts
        low = watts
        high = peak = 0
        row = row0
        gaps = 0
        for t in range(-100000, 850000, 10):
            if t in events:
                row = events[t]
            code = row[10]
            if code is None:
                gaps += 1
            p = m.step(
                watts, code or 0, code is not None and not (row[9] & (1 << row[15]))
            )
            if t >= 0:
                low = min(low, p)
                high = max(high, p)
                peak = max(peak, m.negative)
        out.append(
            [name, watts, delay, gaps, round(low, 6), round(high, 6), round(-peak, 5)]
        )
    sweep = []
    if name.endswith("pk1"):
        if ratios is None:
            ratios = [(n, 0 if n is None else passive(7140, turns=n))
                      for n in (None, 0, 0.25, 0.5, 1, -1)]
        for turns, ratio in ratios:
            m = PathModel(Fixture(decoder=True, off_ratio=ratio))
            for _ in range(200):
                m.step(row0)
            m.monitor.events.clear()
            row = row0
            for t in range(500, 850001, 500):
                if t in events:
                    row = events[t]
                m.step(row)
            hot = [
                e["contact"] for e in m.monitor.events if e["first_overlap"] is not None
            ]
            sweep.append(
                [
                    name,
                    "ideal" if turns is None else turns,
                    round(8 * ratio, 7),
                    len(hot),
                    " ".join(hot),
                ]
            )
    return out, sweep


if __name__ == "__main__":
    from pathlib import Path

    d = Path(sys.argv[2])
    with open(sys.argv[1]) as f:
        tasks = [list(g) for k, g in groupby(csv.DictReader(f), lambda x: x["build"])]
    with (
        ProcessPoolExecutor(6) as pool,
        open(d / "alc-routes.csv", "w", newline="") as f,
        open(d / "feedthrough.csv", "w", newline="") as h,
    ):
        a = csv.writer(f, lineterminator="\n")
        b = csv.writer(h, lineterminator="\n")
        a.writerow("build W delay_us missing_P0_ticks min_W max_W min_TP8_V".split())
        b.writerow("build turns off_W overlaps groups".split())
        for x, y in pool.map(trial, tasks):
            a.writerows(x)
            b.writerows(y)

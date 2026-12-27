"""Replay stock pin transitions against alternative RF envelopes. No live ports."""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from itertools import groupby

from rf_path import Fixture, PathModel


def decode(r):
    def v(k):
        return int(r[k])

    return (
        0,
        v("RF1"),
        v("RF0"),
        v("RA7"),
        0,
        v("KOUT"),
        v("x20"),
        v("x21"),
        v("x22"),
        v("alc"),
        int(r["P0"]) if r["P0"] else None,
        0,
        3,
        0,
        v("KIN"),
        v("RD7"),
    )


def replay(task, detailed=False):
    name, rows = task
    phases = {k: list(g) for k, g in groupby(rows, lambda x: x["phase"])}
    for group in [
        ("counter_ptt", "14060", "7140", "7160", "counter_end"),
        ("arm", "tune", "tune_end"),
        ("ant_rx", "ant_ptt", "ant_tx", "ant_rx_end"),
        ("SWR trip_ptt", "SWR trip"),
        ("Drive trip_ptt", "Drive trip"),
        ("link_ptt", "link"),
    ]:
        tune = "arm" in group
        for watts, cable, decay, shunt in [
            (5 if tune else 8, "Connected", 1.5, "insert"),
            (5 if tune else 8, "Open cable", 0, "insert"),
            (5 if tune else 8, "Open cable", 5, "insert"),
            (65, "Connected", 1.5, "insert"),
            (65, "Slow radio", 1.5, "insert"),
            (65, "Open cable", 1.5, "insert"),
            (5 if tune else 8, "Connected", 1.5, "direct"),
            (5 if tune else 8, "Connected", 1.5, "open"),
        ]:
            if detailed and (watts == 65 or cable != "Connected" or shunt != "insert"):
                continue
            path = PathModel(
                Fixture(
                    drive=watts,
                    cable=cable,
                    decay=decay,
                    shunt=shunt,
                    decoder=name.endswith("pk1"),
                )
            )
            for _ in range(20):
                path.step(decode(phases[group[0]][0]), False)
            for phase in group:
                data = phases[phase]
                edges = {round(float(r["ms"]) * 2): decode(r) for r in data}
                start = len(path.monitor.events)
                zero = path.now - 0.5
                minimum = watts
                for j in range(1, max(edges) + 1):
                    if j in edges:
                        row = edges[j]
                    state = path.step(
                        row,
                        phase not in ("arm", "ant_rx") and not phase.endswith("_end"),
                    )
                    minimum = min(minimum, state["drive"])
                events = path.monitor.events[start:]
                if detailed:
                    for e in events:
                        yield name, phase, zero, e
                    continue
                hot = [e["contact"] for e in events if e["first_overlap"] is not None]

                def series(k):
                    return "|".join(str(v) for v, g in groupby(x[k] for x in data))

                yield [
                    name,
                    phase,
                    watts,
                    cable,
                    decay,
                    shunt,
                    series("alc"),
                    series("P0"),
                    series("KIN"),
                    series("KOUT"),
                    round(minimum, 3),
                    len(events),
                    sum(e["command_w"] > 0.1 for e in events),
                    len(hot),
                    " ".join(sorted(set(hot))),
                    sum("settled" not in e for e in events),
                ]


def run(task):
    return list(replay(task))


if __name__ == "__main__":
    with open(sys.argv[1]) as f:
        tasks = [
            (k, list(g)) for k, g in groupby(csv.DictReader(f), lambda x: x["build"])
        ]
    assert len(tasks) == 37
    with ProcessPoolExecutor(7) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build phase watts cable decay shunt alc P0 KIN KOUT min_drive commands at_command overlap contacts incomplete".split()
        )
        for a in pool.map(run, tasks):
            w.writerows(a)
            f.flush()

"""Compare two-input, duplicate-label and open-path interpretations of sheet 35."""

import csv
import sys
from itertools import groupby

from recovery_study import Contacts, Fixture, PathModel, Timing, bridges, decode


class Shunt:
    def __init__(self, kind):
        if kind not in ("paired", "duplicate", "literal", "skew"):
            raise ValueError(kind)
        self.kind = kind
        self.c = Contacts(Timing(5, 3, 1))
        if kind == "skew":
            self.c.overrides["out"] = Timing(6, 4, 1)

    def step(self, t, b):
        self.c.advance(t)
        command = bool(b & (512 if self.kind == "duplicate" else 768))
        for k in ("in", "out"):
            self.c.set(t, k, command)
        a, b = (self.c.actual.get(k, False) for k in ("in", "out"))
        if a != b or (not a and self.kind == "literal"):
            return "open"
        return "insert" if a else "direct"


def study(f):
    for name, g in groupby(csv.DictReader(f), lambda x: x["build"]):
        if not name.endswith("pk1"):
            continue
        phases = {k: list(v) for k, v in groupby(g, lambda x: x["phase"])}
        for group in [
            ("counter_ptt", "14060", "7140", "7160"),
            ("arm", "tune"),
            ("ant_rx", "ant_ptt", "ant_tx"),
        ]:
            path = PathModel(Fixture(decoder=True, drive=5 if "arm" in group else 8))
            shunts = [Shunt(k) for k in ("paired", "skew", "duplicate", "literal")]
            initial = decode(phases[group[0]][0])
            for _ in range(20):
                for s in shunts:
                    s.step(path.now, initial[7])
                path.step(initial, False)
            for phase in group:
                edges = {round(float(r["ms"]) * 2): decode(r) for r in phases[phase]}
                totals = {s: [0.0] * 9 for s in shunts}
                khz = int(phase) if phase.isdigit() else 7140
                for j in range(1, max(edges) + 1):
                    if j in edges:
                        row = edges[j]
                    t = path.now
                    p = path.step(row, phase not in ("arm", "ant_rx"))["meter"]
                    for s in shunts:
                        mode = s.step(t, row[7])
                        if p <= 0.1:
                            continue
                        v = totals[s]
                        v[["insert", "direct", "open"].index(mode)] += 0.5
                        v[3] += 0.5 * bool(s.c.pending)
                        if phase.isdigit() or phase == "tune":
                            m = bridges(
                                path.contacts,
                                khz,
                                75 - 30j,
                                p,
                                mode == "insert",
                                mode != "open",
                            )
                            v[4] += m[1] * 0.0005
                            for k, x in enumerate(m):
                                v[5 + k] = max(v[5 + k], x)
                for s, v in totals.items():
                    if not phase.isdigit() and phase != "tune":
                        v[4:] = [None] * 5
                    yield [
                        name,
                        phase,
                        s.kind,
                        *[round(x, 5) if x is not None else "" for x in v],
                    ]


if __name__ == "__main__":
    with open(sys.argv[1]) as f, open(sys.argv[2], "w", newline="") as out:
        w = csv.writer(out, lineterminator="\n")
        w.writerow(
            "build phase wiring insert_ms direct_ms open_ms moving_ms reflected1_J F1 R1 F2 R2".split()
        )
        w.writerows(study(f))

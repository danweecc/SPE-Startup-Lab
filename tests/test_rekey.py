"""Offline consistency tests for paired stock PTT traces."""

import csv
import unittest
from collections import Counter, defaultdict
from pathlib import Path


def groups(name, *extra):
    out = defaultdict(list)
    with (
        Path(__file__).parent.parent / "hardware" / "rf-study" / (name + ".csv")
    ).open() as f:
        for r in csv.DictReader(f):
            out[(r["build"], *(int(r[k]) for k in extra))].append(r)
    return out


def edges(v, k):
    return [int(b["us"]) for a, b in zip(v, v[1:]) if a[k] != b[k]]


class Rekey(unittest.TestCase):
    def test_phase(self):
        a = groups("rephase", "gap", "offset")
        b = groups("respi", "gap", "offset")
        self.assertEqual(a.keys(), b.keys())
        self.assertEqual(len(a), 1480)
        for key, v in a.items():
            n, gap, offset = key
            dt = 500 - offset % 500
            self.assertEqual(b[key][0]["reports"], f"{dt}=0" if gap >= dt else "")
            self.assertEqual(bool(edges(v, "KIN")), gap >= dt)

    def test_timer(self):
        a = groups("recount")
        self.assertEqual(len(a), 37)
        for v in a.values():
            self.assertEqual(len(v), 27)
            self.assertEqual(
                [int(r["timer"]) for r in v[1:13]], list(range(10, -1, -1)) + [255]
            )
            self.assertEqual([int(r["state"]) for r in v[:14]], [2] + [5] * 11 + [0, 1])
            self.assertEqual(
                [(r["us"], r["tag16"]) for r in v if r["tag16"]],
                [("500", "0"), ("6500", "1")],
            )

    def test_link(self):
        a = groups("relink", "gap", "quiet")
        self.assertEqual(len(a), 222)
        for (name, gap, q), v in a.items():
            self.assertEqual(
                [(int(r["us"]), r["tag16"]) for r in v if r["tag16"]],
                [(500, "0"), (max(gap + 500, 6500), "1")],
            )
            for k in "RF1 KIN KOUT filter RA7 inhibit".split():
                self.assertEqual(edges(v, k), edges(a[name, gap, 0], k))

    def test_sequence(self):
        a = groups("rekey", "gap")
        self.assertEqual(len(a), 481)
        for gap, count in [
            (500, 11),
            (10000, 11),
            (15000, 34),
            (25000, 34),
            (30000, 37),
            (50000, 37),
        ]:
            z = [v for (n, g), v in a.items() if g == gap]
            self.assertEqual(sum(bool(edges(v, "KOUT")) for v in z), count)
            for v in z:
                self.assertEqual(len(edges(v, "KIN")), 2)
                self.assertEqual(len(edges(v, "RF1")), 2)
        z = [v for (n, g), v in a.items() if g == 500]
        self.assertEqual(
            Counter(
                edges(v, "inhibit")[-1] - edges(v, "RF1")[-1]
                for v in z
                if edges(v, "inhibit")
            ),
            {510: 27, 5510: 6},
        )
        self.assertEqual(sum(len(edges(v, "filter")) == 4 for v in z), 8)

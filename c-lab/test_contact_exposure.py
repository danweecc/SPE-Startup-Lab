import csv
import unittest
from collections import Counter
from itertools import groupby
from pathlib import Path

from contact_exposure import report

D = Path(__file__).resolve().parents[1] / "hardware/rf-study"


def rows(name):
    with (D / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


class Evidence(unittest.TestCase):
    def test_capture(self):
        def edges(data):
            result = []
            for r in data:
                k = [
                    r[x]
                    for x in ["phase", "RF1", "KIN", "KOUT", "x20", "x21", "x22", "ptt"]
                ]
                if not result or result[-1][1] != k:
                    result.append((r["us"], k))
            return result

        def read(name):
            return {n: edges(g) for n, g in groupby(rows(name), lambda x: x["build"])}

        self.assertEqual(read("subband"), read("exposure-pins"))

    def test_model(self):
        data = rows("exposure")
        self.assertEqual(
            [list(x.values()) for x in data], [[str(v) for v in x] for x in report(D)]
        )
        self.assertEqual(len({x["build"] for x in data}), 16)

        def count(k, group):
            return sum(
                x["scenario"] == k
                and x["group"] == group
                and int(x["above_point_one_W"]) > 0
                for x in data
            )

        self.assertEqual(
            [
                count(k, "C")
                for k in (
                    "base",
                    "quiet",
                    "RA7 gate",
                    "RF0 gate",
                    "slow transfer",
                    "tail",
                )
            ],
            [7, 0, 2, 0, 9, 9],
        )
        self.assertEqual(count("base", "KIN"), 9)

    def test_modes(self):
        a = rows("timer-modes")
        self.assertEqual(len(a), 35)
        for r in a:
            self.assertEqual(
                r["adjacent_modes"], "0" if r["case"] == "bypass" else "0 2"
            )

    def test_stress(self):
        a = rows("transfer-stress")
        self.assertEqual(Counter(x["after_peer_loss"] for x in a), {"FAULT": 37})
        for r in a:
            self.assertGreater(int(r["bias_ticks"]), 0)
            self.assertEqual(
                sum(
                    int(r[k])
                    for k in ["key", "unkey", "frequency", "idle_trip", "button"]
                ),
                100,
            )

"""Firmware-free consistency tests for the paired SPI experiments."""

import csv
import unittest
from collections import Counter
from pathlib import Path


def rows(name):
    with (Path(__file__).parent.parent / "hardware" / "rf-study" / (name + ".csv")).open(
        encoding="utf-8-sig"
    ) as f:
        return list(csv.DictReader(f))


class Arbitration(unittest.TestCase):
    def test_matrix(self):
        from signal_matrix import matrix, BASE

        with (BASE / "signals.csv").open() as f:
            actual = list(csv.reader(f))
        self.assertEqual(len(actual), 38)
        self.assertEqual(actual, [list(map(str, row)) for row in matrix()])

    def test_rings(self):
        a = rows("queue2")
        self.assertEqual(len({(x["build"], x["cpu"]) for x in a}), 74)
        self.assertEqual(sum(int(x["words"]) for x in a), 20381)
        self.assertEqual(sum(int(x["overflow"]) for x in a), 701)
        self.assertFalse(any(int(x["unmatched"]) for x in a))
        self.assertEqual(len({x["build"] for x in a if int(x["overflow"])}), 14)
        self.assertTrue(
            all(
                x["cpu"] == "1" and x["priority"] == "0"
                for x in a
                if int(x["overflow"])
            )
        )

    def test_withheld(self):
        counts = Counter()
        for x, y in zip(rows("stages"), rows("drop"), strict=True):
            for k in ["build", "radio", "shift"]:
                self.assertEqual(x[k], y[k])
            counts[x["inhibit"], y["inhibit"]] += 1
        self.assertEqual(counts, {("1", "2"): 124, ("2", "2"): 58, ("3", "3"): 8})

    def test_responses(self):
        a = rows("replay")
        changed = Counter()
        for x in a:
            if x["ms"] == "0.0":
                first = x
            for k in ["mask", "RF0", "RG01", "aux", "RF1"]:
                if x[k] != first[k]:
                    changed[x["phase"], x["case"], k, x["build"]] += 1
        counts = Counter(k[:3] for k in changed)
        self.assertFalse(
            any(case == "control" or pin == "RF1" for phase, case, pin in counts)
        )
        for case, pin, n in [
            ("release", "mask", 4),
            ("power_flip", "RG01", 6),
            ("route_flip", "aux", 37),
            ("input_flip", "aux", 37),
            ("operate_flip", "RF0", 37),
        ]:
            self.assertEqual(counts["keyed", case, pin], n)
        self.assertEqual(counts["after_key13", "prior", "RF0"], 37)

    def test_module(self):
        a = rows("peer_heat")
        warn = {x["build"] for x in a if x["AN8"] == "160" and x["RF1_ms"]}
        self.assertEqual(len(warn), 4)
        self.assertEqual(len({x["build"] for x in a}), 37)
        self.assertFalse(any(x["RF1_ms"] for x in a if int(x["AN8"]) < 160))
        for x in rows("relay"):
            expected = x["build"] in warn and x["delivered_AN8"] == "160"
            self.assertEqual("POSSIBLE MODULE FAULT" in x["display"], expected)
            self.assertEqual(bool(x["RF1_ms"]), expected)

    def test_pair(self):
        a = rows("dual")
        self.assertEqual(len({(x["build"], x["side"], x["case"]) for x in a}), 888)
        for x in a:
            tx = x["case"] in ("key", "fresh")
            self.assertEqual(x["mode"] == "TX", tx)
            self.assertEqual(x["mask"], x["side"] if tx else "3")
            self.assertEqual(x["ack"], x["mask"])
            self.assertEqual(int(x["corrupt"]) > 0, x["case"] == "stale")
            if not tx:
                self.assertEqual(x["observed"], "3")
        for x in rows("link-check"):
            if x["stage"] != "tx":
                self.assertEqual((x["mask"], x["mode"]), ("3", "FAULT"))
            self.assertEqual((x["permit1"], x["permit2"]), ("0", "0"))

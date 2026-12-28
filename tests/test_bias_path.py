"""Offline schematic model and evidence consistency checks."""

import csv
import unittest
from pathlib import Path

from bias_path import bias_path


def data(name):
    with (
        Path(__file__).parent.parent / "hardware" / "rail-study" / (name + ".csv")
    ).open() as f:
        return list(csv.DictReader(f))


class BiasTests(unittest.TestCase):
    def test_no_voltage_comparator(self):
        for v in (0, 1, 36, 48):
            self.assertFalse(bias_path(False, False, v).positive)
            self.assertFalse(bias_path(True, True, v).positive)
            gate = bias_path(True, False, v)
            self.assertTrue(gate.positive)
            self.assertEqual(gate.drain_available, v > 0)

    def test_transport(self):
        s = data("supply-schedule")
        self.assertEqual(len(s), 296)
        for x in s:
            self.assertEqual(float(x["M23_enable"]) - float(x["queue_ms"]), 1)
            self.assertEqual(float(x["RF0"]) - float(x["M23_enable"]), 0.5)
            if x["keyed"] == "1":
                self.assertEqual(float(x["P16"]), 0.5)
        self.assertEqual(sum(bool(x["M30"]) for x in s if x["keyed"] == "1"), 132)

    def test_inhibit(self):
        a = data("inhibit-pair")
        steady = {
            (x["build"], x["side"], x["omit30"]): x
            for x in a
            if x["ptt"] != "0" and x["AN1"] == "0"
        }
        self.assertEqual(len(steady), 148)
        for (n, side, omit), x in steady.items():
            self.assertEqual(x["RF1"], "0")
            self.assertEqual(
                x["RB15_14"], side if omit == "0" and x["count30"] == "1" else "3"
            )
            self.assertEqual(int(x["RG1_0"]), 3 - int(side))
        self.assertEqual(sum(x["count30"] == "1" for x in steady.values()), 132)

    def test_rearm(self):
        a = data("ready-check")
        self.assertEqual(len({(x["build"], x["case"]) for x in a}), 296)
        for x in a:
            self.assertEqual((x["permit1"], x["permit2"]), ("0", "0"))
            if x["case"].endswith("retry"):
                self.assertGreater(float(x["end_W"]), 0)
            else:
                self.assertEqual(float(x["peak"]), 0)
            if x["case"] in ("held", "start", "change"):
                self.assertEqual((x["mode"], x["any_request"]), ("HOLD", "0"))
            if x["case"] == "drive":
                self.assertEqual((x["mode"], x["comparator"]), ("FAULT", "1"))

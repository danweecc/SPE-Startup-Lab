"""Cross-check the strict CPU2 bench against independent stock traces."""

import csv
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "hardware"


def data(name):
    with (ROOT / name).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


class StrictEvidence(unittest.TestCase):
    def setUp(self):
        self.stock = {x["build"]: x for x in data("strict-study/stock.csv")}
        self.assertEqual(len(self.stock), 37)

    def cases(self, key, n):
        rows = data(f"strict-study/{key}.csv")
        self.assertEqual(Counter(r["build"] for r in rows), {k: n for k in self.stock})
        return rows

    def test_gates(self):
        self.assertEqual(
            Counter(x["multiplier"] for x in self.stock.values()), {"1": 7, "2": 30}
        )
        power = {
            (x["build"], x["level"]): x
            for x in data("power-study/power-path.csv")
            if x["case"] == "default"
        }
        seen = set()
        for row in data("strict-study/gates.csv"):
            key = row["build"], row["level"]
            self.assertNotIn(key, seen)
            seen.add(key)
            p = power[key]
            ref = self.stock[key[0]]
            self.assertEqual(row["multiplier"], ref["multiplier"])
            self.assertEqual(float(row["gate_ms"]), int(ref["open_ticks"]) / 2)
            for k in [1900, 7100, 14050, 14051, 28500, 50500]:
                self.assertEqual(
                    int(row[f"k{k}"]), k + (k % 2 if ref["multiplier"] == "2" else 0)
                )
            self.assertEqual((row["loss"], row["return"]), ("0", "7100"))
            self.assertEqual((row["P1"], row["RG10"]), (p["P1"], p["RG10"]))
            if key[0].endswith("pk4"):
                self.assertEqual(row["RA6"], p["RA6"])
            self.assertGreater(int(row["min_capture_reads"]), 0)
        self.assertEqual(seen, set(power))

    def test_stale(self):
        for r in self.cases("board", 8):
            if r["case"] == "constant":
                self.assertEqual(r["mode"], "TX")
            if r["case"] == "stale":
                self.assertEqual(
                    (r["mode"], r["mask"], r["both_inhibited_ms"]),
                    ("FAULT", "3", "25.0"),
                )
            if r["mode"] == "FAULT":
                self.assertEqual(r["after_clear"], "FAULT")

    def test_inhibit(self):
        for r in self.cases("link", 6):
            self.assertEqual((r["permit1"], r["permit2"]), ("0", "0"))
            if r["stage"] != "tx":
                self.assertEqual((r["mask"], r["cpu2"], r["mode"]), ("3", "1", "FAULT"))
        for r in self.cases("dual", 24):
            if r["case"] in ("stale", "both", "conflict", "swap"):
                self.assertEqual((r["mode"], r["mask"]), ("HOLD", "3"))
            if r["case"] == "fresh":
                self.assertEqual(r["mode"], "TX")

    def test_selector_faults(self):
        rows = data("strict-study/faults.csv")
        self.assertEqual(
            Counter(x["case"] for x in rows),
            {"enable": 37, "selector": 37, "unused": 6, "aux": 4},
        )
        for x in rows:
            if x["case"] == "aux":
                self.assertTrue(x["build"].endswith("pk4"))
                self.assertEqual(x["initial_V"], x["injected_V"])
                self.assertEqual(x["mode"], "TX")
                continue
            self.assertNotEqual(x["initial_V"], x["injected_V"])
            self.assertEqual(x["mode"], "FAULT")
            self.assertLess(float(x["inhibited_ms"]), float(x["fault_ms"]))

    def test_requalification(self):
        for x in self.cases("sequence", 8):
            if x["stage"] == "sag":
                self.assertEqual(x["end_mask"], "3")
                self.assertEqual(x["mode"], "HOLD")
                self.assertGreaterEqual(float(x["ready_ms"]), 23)
            if x["stage"] == "rekey":
                self.assertEqual(x["mode"], "TX")
            if x["stage"] == "band":
                self.assertEqual(x["end_mask"], "3")
                self.assertLess(float(x["expander_ms"]), float(x["P0_ms"]))

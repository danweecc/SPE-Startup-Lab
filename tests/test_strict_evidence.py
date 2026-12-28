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

    def test_p0_curves(self):
        def lookup(table):
            return {(x["build"], x["level"]): x for x in data(table)}

        old = lookup("strict-study/gates.csv")
        new = lookup("p0-study/gates.csv")
        self.assertEqual(old.keys(), new.keys())
        self.assertEqual(sum(x["P0_base"] != x["P0_stock"] for x in old.values()), 83)
        rows = data("p0-study/stock.csv")
        self.assertEqual(len(rows), 110)
        self.assertEqual(len({x["steps"] for x in rows}), 12)
        for row in rows:
            key = row["file"], row["level"]
            self.assertEqual(row["command"], old[key]["P0_stock"])
            self.assertEqual(new[key]["P0_command"], row["command"])
            self.assertEqual(row["diffs"], "0")
            curve = dict(tuple(map(int, p.split("="))) for p in row["steps"].split())
            offset = curve[max(t for t in curve if t <= 24)]
            self.assertEqual(int(row["base"]) - offset, int(row["command"]))
            self.assertEqual(curve[max(curve)], 0)
            if row["extra"]:
                self.assertEqual(int(row["extra"].split("=")[1]), 113 - offset)
        tracking = data("p0-study/tracking.csv")
        self.assertEqual({x["build"] for x in tracking}, self.stock.keys())
        self.assertEqual(sum(int(x["comparisons"]) for x in tracking), 2200)

    def test_rf1_and_mute(self):
        for name, count in (("sequence", 8), ("adjacent", 2), ("faults", 8), ("overlap", 24)):
            rows = data(f"p0-study/{name}.csv")
            self.assertEqual(Counter(r["build"] for r in rows), {k: count for k in self.stock})
        for x in data("p0-study/sequence.csv"):
            transmitting = x["stage"] in ("key", "rekey")
            self.assertEqual(int(x["RF1"]), int(not transmitting))
            self.assertEqual(int(x["bias"]), int(transmitting))
            self.assertEqual(int(x["watts_present"]), int(transmitting))
        for x in data("p0-study/adjacent.csv"):
            self.assertFalse(x["input_overlap_ms"] or x["output_overlap_ms"])
            self.assertFalse(x["RF1_low_ms"])
            if x["mute"] == "True":
                self.assertEqual(x["mode"], "HOLD")
                self.assertNotEqual(x["before"], x["keyed"])
                self.assertLess(float(x["zero_output_ms"]), float(x["pending_ms"]))
            else:
                self.assertEqual(x["mode"], "FAULT")
                self.assertFalse(x["pending_ms"] or x["last_command_ms"])
                self.assertEqual(x["before"], x["keyed"])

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

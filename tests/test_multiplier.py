"""Check published paired runs without proprietary images."""

import csv
import unittest
from collections import Counter
from pathlib import Path


def rows(label):
    with (
        Path(__file__).parent.parent
        / "hardware"
        / "rf-study"
        / ("multiplier-" + label + ".csv")
    ).open() as f:
        return list(csv.DictReader(f))


class Multiplier(unittest.TestCase):
    def test_limits(self):
        a = rows("limits")
        self.assertEqual(len({(r["build"], r["code"]) for r in a}), 165)
        v = [r for r in a if r["code"] in ("", "0")]
        self.assertEqual(len({r["build"] for r in v}), 37)
        self.assertEqual(
            Counter(int(r["limit_dW"]) for r in v),
            {10500: 13, 11000: 16, 11200: 1, 12000: 6, 20500: 1},
        )
        self.assertEqual(sum("corrected>=" in r["qualification"] for r in v), 8)
        self.assertEqual(
            [r["build"] for r in a if r["MID_after"] == "0"], ["13_08_20_D.pk1"]
        )
        self.assertEqual(
            [(r["build"], r["code"]) for r in a if r["limit_dW"] == "16000"],
            [("08_06_26_A.pk1", "3")],
        )

    def test_reachable_levels(self):
        path=Path(__file__).resolve().parents[1]/"evidence"/"output-levels.csv"
        with path.open() as f:
            data=list(csv.DictReader(f))
        self.assertEqual(len(data),494)
        self.assertEqual(len({(x["build"],x["initial"]) for x in data}),110)
        self.assertEqual([x["build"] for x in data if x["initial"]=="1" and x["first_dW"]],["13_08_20_D.pk1"])
        self.assertTrue(all(bool(x["first_dW"])==(x["initial"]!=x["after"]) for x in data))
        self.assertFalse(any(x["first_dW"] for x in data if x["initial"]=="0" or x["build"].endswith("pk5")))

    def test_paired(self):
        a = rows("trials")
        data = {(r["build"], r["case"], r["ms"], r["pct"]): r for r in a}
        self.assertEqual(len(data), 2676)
        changed = Counter()
        for (n, c, t, p), r in data.items():
            if p != "80":
                continue
            other = data[n, c, t, "120"]
            for k in ("cell", "forward", "reverse", "peak_dW"):
                self.assertEqual(r[k], other[k], (n, c, t, k))
            if c == "base":
                self.assertLess(int(r["mean_dW"]), int(other["mean_dW"]))
                self.assertNotEqual(r["meter"], other["meter"])
                for k in ("P0", "P1", "alc", "PA_SWR", "ANT_SWR"):
                    self.assertEqual(r[k], other[k])
            if t in ("250", "900"):
                continue
            if r["first_inhibit_ms"] != other["first_inhibit_ms"]:
                changed[c] += 1
                if c in ("pin5", "pin5_reverse"):
                    self.assertEqual(r["first_inhibit_ms"], "")
                    self.assertTrue(other["first_inhibit_ms"])
                    self.assertEqual(
                        (r["mean_dW"], other["mean_dW"], r["peak_dW"]),
                        ("40", "60", "50"),
                    )
        self.assertEqual(
            changed, {"pin5": 6, "pin5_reverse": 2, "pin30": 4, "near30": 4}
        )

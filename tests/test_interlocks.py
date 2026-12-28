"""Firmware-free checks of measured results and byte-order model."""

import csv
import unittest
from collections import Counter

from interlock_report import H, path, words


def rows(name):
    with (H / (name + ".csv")).open(encoding="utf8") as f:
        return list(csv.DictReader(f))


class Interlocks(unittest.TestCase):
    def test_families(self):
        r = rows("rf0-peer")
        self.assertEqual(len({x["build"] for x in r}), 37)
        by = {(x["build"], x["stage"]): x["RF0"] for x in r}
        for n in {x["build"] for x in r}:
            observed = [
                "".join(by[n, k + code] for k in ("rx", "tx", "off")) for code in "0132"
            ]
            expect = ["111", "000", "000", "111"]
            if n.endswith("pk1"):
                expect = (
                    ["000", "111", "010", "000"]
                    if n != "08_06_26_A.pk1"
                    else ["000", "111", "111", "111"]
                )
            self.assertEqual(observed, expect, n)

    def test_trip_order(self):
        r = rows("rf0-faults")
        for run, count in [("rf0", 15), ("rfdrive", 35)]:
            for event, n in [
                ("control", 0),
                ("Drive trip", 37),
                ("SWR trip", count),
                ("temp", 26),
                ("AN8_300", 4),
                ("AN0_300", 6),
            ]:
                cases = [x for x in r if x["run"] == run and x["stage"] == event]
                self.assertEqual(len(cases), 37)
                edges = [x for x in cases if x["RF0_ms"]]
                self.assertEqual(len(edges), n, event)
                if run == "rfdrive" and event.endswith("trip"):
                    for x in edges:
                        self.assertLess(float(x["RF1_ms"]), float(x["RF0_ms"]))

    def test_hold(self):
        r = rows("rf0-hold")
        self.assertEqual(len(r), 14)
        for x in r:
            t = int(x["temperature"])
            i = sum(t >= threshold for threshold in [30, 35, 40, 45, 50, 60])
            self.assertEqual(
                int(x["initial_count"]), [30, 60, 120, 180, 240, 300, 360][i] * 2000
            )
            self.assertEqual(x["delta_1000ms"], "2000")
            self.assertEqual(x["final_RF0"], str(int(t >= 40)))
            self.assertEqual(x["after_39"], "0")

    def test_switch(self):
        r = rows("rf0-thermal")
        keyed = [x for x in r if x["stage"] == "7140" and x["mode"] == "0"]
        self.assertEqual(len(keyed), 37)
        self.assertEqual(
            sum(
                x["time_RF0"] == "0.5:0 92.5:1 417.0:0"
                and x["time_code"] == "32.5:1 92.0:0 416.5:1"
                for x in keyed
            ),
            13,
        )
        for x in r:
            if int(x["mode"]) >= 4 and x["stage"] in ("force_cold", "release_cold"):
                self.assertEqual(x["RG13"], x["force"])
        self.assertEqual(
            Counter(
                x["P1"]
                for x in r
                if x["build"].endswith("pk4") and x["stage"] == "sample232"
            ),
            {"195": 3, "230": 1},
        )

    def test_taurus_full(self):
        r = {x["stage"]: x for x in rows("rf0-thermal") if x["mode"] == "-3"}
        for stage, power, pot in [
            ("sample232", "FULL", "195"),
            ("sample235", "HALF", "95"),
        ]:
            self.assertIn(power, r[stage]["LCD_bottom"])
            self.assertEqual((r[stage]["RA6"], r[stage]["P1"]), ("0", pot))

    def test_filter(self):
        self.assertEqual(path("overlap", 128, 0x8080), [128, 0, 0x8100, 0x8180, 0x8080])
        self.assertEqual(path("gap", 1, 1), [1, 0, 1])
        r = rows("filter-observed")
        self.assertEqual(len(r), 806)
        for x in r:
            seq = [int(a, 16) for a in x["actual"].split()]
            self.assertEqual(words(path(x["kind"], seq[0], seq[-1])), x["actual"])
        self.assertEqual(sum(int(x["carry"]) for x in rows("filter-pairs")), 2)

    def test_coverage(self):
        r = rows("io-coverage")
        self.assertEqual(len({x["build"] for x in r}), 37)
        keys = ("cpu", "type", "resource")
        observed = Counter(tuple(x[k] for k in keys) + (x["observed"],) for x in r)
        self.assertEqual(observed["P", "gpio", "RF0 output", "stock"], 37)
        for x in rows("io-gaps"):
            for side in ("stock", "candidate", "both"):
                self.assertEqual(
                    observed[tuple(x[k] for k in keys) + (side,)],
                    int(x[side if side == "both" else side + "_only"]),
                )


if __name__ == "__main__":
    unittest.main()

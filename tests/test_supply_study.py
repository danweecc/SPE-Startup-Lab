"""Evidence regressions, no product images required."""

import unittest
from collections import Counter

from supply_compare import D, compare, rows, unique


class Study(unittest.TestCase):
    def test_adc(self):
        samples = rows(D / "fault-chain.csv")
        self.assertEqual(len(unique(samples, "case")), 37 * 44)
        self.assertEqual(
            Counter(r["case"] for r in samples if r["RF1"] == "1"),
            {"M5_1023": 37, "M1_1023": 10, "P0_1023": 6, "P8_1023": 6},
        )
        flags = rows(D / "flags.csv")
        self.assertEqual(len(unique(flags, "case")), 148)
        for r in samples + flags:
            expected = (
                "M0 M1 M2 M3 M4 M5 M8 P0 P1 P2 "
                + ("P3 P4 P5 " if r["build"].endswith("pk1") else "")
                + "P8"
            )
            self.assertEqual(r["requests"], expected)
            self.assertEqual(
                (r["INT34"], r["portA_reads"], r["RF1_pre"]), ("0x0", "0", "0")
            )
            if r["case"].startswith(("pins", "flags")):
                self.assertEqual(int(r["RA1514"], 16), int(r["case"][-1]) << 14)
                self.assertFalse(r["edges"])
                if r["case"].startswith("flags"):
                    i = int(r["case"][-1])
                    self.assertEqual(
                        int(r["pending_INT34"], 16),
                        (i & 1) * 0x8000 + (i >> 1) * 0x80000,
                    )

    def test_capture(self):
        sites = rows(D / "ic-sites.csv")
        self.assertEqual(
            Counter(r["reload"] for r in sites),
            {"2": 30, "5": 7, "100": 52, "1000": 96},
        )
        reloads = unique([r for r in sites if r["cpu"] == "P"], "IC")
        trials = unique(rows(D / "capture-loss.csv"), "IC")
        self.assertEqual(trials.keys(), reloads.keys())
        for k, r in trials.items():
            self.assertEqual(int(r["TRISA"], 16) & 49152, 49152)
            self.assertEqual(int(r["lost_mask"]), 15 ^ (1 << (int(r["IC"]) - 1)))
            self.assertEqual(
                (r["before"], r["recovered_mask"], r["missing_irq"], r["restored_irq"]),
                ("15", "15", "0", "80"),
            )
            self.assertLessEqual(
                abs(float(r["loss_ms"]) - int(reloads[k]["reload"])), 128
            )
            self.assertLessEqual(float(r["return_ms"]), 128)

    def test_supply(self):
        cases = rows(D / "rail-loss.csv")
        self.assertEqual(len(unique(cases, "case")), 259)
        self.assertEqual(
            Counter(r["case"] for r in cases if r["edges"]), {"dissipation": 34}
        )
        for r in cases:
            if r["edges"]:
                self.assertLess(int(r["RF1_ms"]), int(r["RF0_ms"]))
            if r["case"] == "failed":
                self.assertEqual(
                    (r["V"], r["I"]),
                    ("0", "512" if r["build"].endswith(("pk4", "pk5")) else "0"),
                )
        longer = rows(D / "extended.csv")
        self.assertEqual(len(unique(longer, "case")), 9)
        self.assertFalse(any(r["edges"] for r in longer))

    def test_comparison(self):
        evidence = compare()
        self.assertEqual(
            [list(map(str, r)) for r in evidence],
            [list(r.values()) for r in rows(D / "comparison.csv")],
        )
        self.assertEqual(
            Counter(r[1] for r in evidence if r[-2] == "FAULT"),
            {"drive": 37, "swr": 37, "peer_high": 6, "rail": 37},
        )
        for r in evidence:
            if r[-2] == "FAULT":
                self.assertLessEqual(float(r[10]), 5)
                self.assertEqual(float(r[-1]), 0)

"""Firmware-free power and voltage evidence checks."""

import csv
import unittest
from pathlib import Path

from pa_supply import profiles
from rail_feedback import fit, locations, tenths

D = Path(__file__).resolve().parent.parent / "hardware/power-study"


def rows(name):
    with (D / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


class Power(unittest.TestCase):
    def test_core(self):
        a = rows("power-path")
        self.assertEqual(len({(r["build"], r["case"], r["step"]) for r in a}), 925)
        self.assertEqual(len(locations()), 37)
        self.assertEqual(sum(int(x["matched"]) for x in rows("voltage-check")), 147456)
        for r in a + rows("fitted"):
            level = int(r["level"])
            self.assertEqual(r["spi23_level"], r["level"])
            pk = r["build"][-3:]
            self.assertIn(
                (["HALF", "FULL"] if pk == "pk5" else ["LOW", "MID", "MAX"])[level],
                r["LCD"],
            )
            if pk == "pk1":
                self.assertEqual((r["P1"], int(r["RG10"])), ("", [3, 1, 0][level]))
            else:
                self.assertEqual(r["P1"], r[["low", "mid", "max"][level]])
                if r["case"] == "flat":
                    self.assertEqual(r["P1"], "160")
                if r["case"] in ("codes", "both", "fit"):
                    self.assertEqual(int(r["P1"]), [87, 159, 219][level])
            self.assertEqual(int(r["RA6"]), int(pk == "pk4" and level == 2))
            if r["case"] in ("trim", "both") and r["gain"]:
                self.assertEqual(r["gain"], "1100")
            self.assertEqual(r["raw"], r["spi02"])
            self.assertEqual(r["AN1"], r["raw"])
            self.assertEqual(
                int(r["voltage10"]), tenths(int(r["AN1"]), int(r["gain"] or 1000))
            )
            if r["case"] == "fit":
                self.assertEqual(int(r["voltage10"]), [330, 390, 480][level])
        for p in profiles().values():
            for n in p["files"]:
                sample = [r for r in a if r["case"] == "default" and r["build"] == n]
                self.assertEqual(
                    {int(r["level"]) for r in sample},
                    set(range(2 if n.endswith("pk5") else 3)),
                )
                if p["codes"]:
                    self.assertEqual(
                        tuple(int(sample[0][k]) for k in ["low", "mid", "max"]),
                        p["codes"],
                    )

    def test_fit(self):
        for gain in [995, 1000, 1006, 1010, 1013]:
            for codes in [(), (87, 159, 219)]:
                volts, knots = fit((33, 39, 48), dict(gain=gain, codes=codes))
                self.assertEqual(codes, knots)
                self.assertEqual(
                    [tenths(round(v / 0.0782), gain) for v in volts], [330, 390, 480]
                )
        for codes in [(1, 1, 2), (0, 0, 0), (1, 2, 255)]:
            with self.assertRaises(ValueError):
                fit((33, 39, 48), dict(gain=1000, codes=codes))

    def test_lag(self):
        sample = rows("lag")
        self.assertEqual(len(sample), 37)
        for x in sample:
            self.assertEqual(x["ram_ms"], "250")
            self.assertIn(f"V PA {int(x['new10']) / 10:.1f} V", x["display"])
            if x["build"].endswith("pk1"):
                self.assertIn(x["LCD_ms"], ("1100", "1150", "2100"))
            else:
                self.assertEqual(x["LCD_ms"], "300")

    def test_display(self):
        for case in ("varied", "settled"):
            a = rows(case)
            self.assertEqual(len(a), 185)
            for n in locations():
                sample = [r for r in a if r["build"] == n]
                self.assertEqual(
                    len({(r["level"], r["P1"], r["RG10"]) for r in sample}), 1
                )
                self.assertEqual(
                    [int(r["raw"]) for r in sample], [500, 400, 600, 300, 500]
                )
                if (case == "settled" and n != "16_03_16_A_3s.pk1") or not n.endswith(
                    "pk1"
                ):
                    for r in sample:
                        self.assertIn(
                            f"V PA {int(r['voltage10']) / 10:.1f} V", r["LCD"]
                        )

    def test_owner_profile(self):
        from rail_feedback import RX_13

        sample = rows("rx-repeat")
        self.assertEqual(len(sample), 78)
        self.assertEqual(len({x["build"] for x in sample}), 13)
        for x in sample:
            self.assertEqual(x["TX"], "0")
            self.assertEqual(x["actual10"], x["expected10"])
            if x["step"] == "5":
                self.assertEqual((x["OP"], x["RF0"], x["actual10"]), ("0", "1", "0"))
            else:
                v = RX_13[int(x["level"])]
                self.assertEqual((x["OP"], x["RF0"]), ("1", "0"))
                self.assertIn(f"V PA {v:.1f} V", x["refreshed"])
                shown = float(x["LCD"].split("V PA ")[1].split()[0])
                self.assertLessEqual(abs(round(shown * 10) - round(v * 10)), 2)
        self.assertEqual(
            {x["build"] for x in rows("voltage-uses") if x["two_counts_check"] == "1"},
            {n for n in locations() if not n.endswith("pk1")},
        )

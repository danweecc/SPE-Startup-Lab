"""Check the stock detector trace without redistributing the extra package."""
import csv
from pathlib import Path
import unittest

from flash import stock_catalog
from rf_layout import layout
from web_rf import pa_forward_gain

DATA = Path(__file__).resolve().parents[1] / "hardware/stock-swr"


class StockSWR(unittest.TestCase):
    def test_observed_registers(self):
        with (DATA / "comparison.csv").open() as f:
            rows = list(csv.DictReader(f))
        names = {s["name"]: s["images"][0]["sha"] for s in stock_catalog()[:38]}  # archived 38-build cohort
        self.assertEqual(len(rows), 76)
        self.assertEqual({(r["build"], r["load"]) for r in rows},
                         {(name, load) for name in names for load in ("manual", "efhw")})
        for row in rows:
            rf = layout(names[row["build"]])
            self.assertEqual(rf["fast_swr"], int(row["fast_ram"], 16))
            self.assertEqual(rf["antenna_swr"] + 2, int(row["meter_ram"], 16))
            for mode in ("instant", "contacts", "trim"):
                self.assertGreater(int(row[mode+"_readable"]), 0)
                self.assertGreater(int(row[mode+"_main_equal"]), .95 * int(row[mode+"_readable"]))

    def test_gain(self):
        for name, standby, operate in [
            ("08_06_26_A_V3.pk2", 165, 163),
            ("31_07_18_C_15s.pk2", 148, 163),
            ("14_10_15_A_15s.pk2", 163, 163),
            ("17_05_11_A.pk1", 150, 150),
            ("08_06_26_A.pk1", 135, 150),
            ("29_04_25_A_T.pk4", 165, 163),
        ]:
            self.assertEqual(pa_forward_gain(name, False), standby)
            self.assertEqual(pa_forward_gain(name, True), operate)
        self.assertEqual(pa_forward_gain("29_04_25_A_T.pk4", False, 1), 163)

    def test_bridge(self):
        for mode, reverse, meter in [("instant",17,150), ("contacts",17,150), ("trim",28,198)]:
            with (DATA / (mode+"-efhw.csv")).open() as f:
                row = next(r for r in csv.DictReader(f) if r["ms"]=="540")
            self.assertEqual(int(row["AN1"]), reverse)
            self.assertEqual(int(row["main"]), meter)
            self.assertIn(f"{meter/100:.2f}~", row["lcd"])
            self.assertEqual(int(row["AN3"]), 16)


if __name__ == "__main__":
    unittest.main()

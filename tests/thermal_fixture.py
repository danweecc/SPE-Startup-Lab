"""Offline energy balance and AUTO table checks. No original images required."""
import csv
import math
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "simulator"))
from plant import Plant


class Thermal(unittest.TestCase):
    def test_transient(self):
        p = Plant()
        p.environment(True, 23, 1)
        p.heat(1, 500, 1)
        self.assertGreater(p.junction, p.temp)
        self.assertGreater(p.temp, 23)
        rise = 40*(p.junction-23) + 460*(p.temp-23)
        self.assertAlmostEqual(rise, 500-12*(p.temp-23))
        p.environment(False, 23, 1)
        self.assertIsNone(p.junction)
        self.assertAlmostEqual(500*(p.temp-23), rise)
        p.heat(10, 0, 1)
        self.assertAlmostEqual(p.temp, 23+rise/500*math.exp(-120/500))

    def test_environment(self):
        for ambient, airflow in [(23, 1), (32, 0.5), (18, 2), (23, 0)]:
            p = Plant()
            p.environment(True, ambient, airflow)
            for _ in range(2000):
                p.heat(5, 120, 1)
            self.assertAlmostEqual(p.temp, ambient+120/(2+10*airflow))
            self.assertAlmostEqual(p.junction-p.temp, 120/32)
            for _ in range(2000):
                p.heat(5, 0, 1)
            self.assertAlmostEqual(p.temp, ambient)
            self.assertAlmostEqual(p.junction, ambient)

    def test_rules(self):
        def read(path):
            with (ROOT/path).open(encoding="utf-8-sig") as stream:
                return list(csv.DictReader(stream))
        profiles = read("hardware/auto-qualified/profiles.csv")
        stock = read("evidence/carrier-summary.csv")
        rules = re.findall(r"{(\d+),(\d+),(\d+),(\d+)}, /\* (\d+) (\S+)",
                           (ROOT/"c-lab/derating.h").read_text())
        self.assertEqual(len(rules), len(profiles))
        self.assertEqual(len(stock), 110)
        for i, (watts, seconds, mid, drain, index, name) in enumerate(rules):
            self.assertEqual(int(index), i)
            self.assertEqual(profiles[i]["name"], name)
            rows = [r for r in stock if r["build"] == name]
            self.assertEqual(len(rows), 2 if name.endswith(".pk5") else 3)
            for row in rows:
                self.assertEqual(int(watts)*10, int(row["highest_limit_dW"] or 0))
                self.assertEqual(int(seconds)*1000 + bool(int(seconds)),
                                 int(row["highest_timer_ticks"] or 0))
            self.assertEqual(int(mid), 1120 if name=="13_08_20_D.pk1" else 0)
            self.assertEqual(int(drain), int(name.endswith(".pk1")))


if __name__ == "__main__":
    unittest.main()

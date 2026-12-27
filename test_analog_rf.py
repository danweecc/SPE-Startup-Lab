"""Firmware-free fixture checks and stock replay invariants."""

import math
import unittest
from collections import Counter
from types import SimpleNamespace as NS

from analog_rf import AnalogRF, Peak, adc
from coverage_dashboard import inventory
from motherboard import Motherboard
from wiring import H, read


class AnalogTests(unittest.TestCase):
    def test_envelope(self):
        q = AnalogRF()
        v = q.step(90, 1, 0.5, 50, 10)
        self.assertEqual(v[:3], [186, 279, 186])
        self.assertEqual(v[4:], [465, 186])
        off = q.step(0, 0, 0, 0, 0.5)
        self.assertLess(off[0], v[0])
        self.assertLess(off[1] / v[1], off[0] / v[0])
        self.assertEqual(off[5], v[5])
        self.assertEqual(q.step(0, 0, 0, 0, 20)[:4], [0] * 4)
        for dt in [0, -1, float("nan")]:
            with self.assertRaises(ValueError):
                q.step(0, 0, 0, 0, dt)
        p = Peak()
        p.step(1.5, 1)
        self.assertAlmostEqual(p.step(0, 220), 1.5 / math.e)
        self.assertEqual(adc(5), 1023)

    def test_rotors(self):
        b = NS(
            r=NS(delta=18000, m=NS(port={3: 0}, c=NS(get=lambda a: 0))),
            live=True,
            follow_3kw=True,
            profile={"model": "2K-FA"},
            rc=True,
            faults=set(),
            pulses=0,
            tach5=0,
        )

        def step():
            for _ in range(6000):
                Motherboard.cooling_step(b)

        step()
        self.assertTrue(b.psu_feedback)
        self.assertGreater(b.pulses, 100)
        b.stall_b = True
        step()
        self.assertFalse(b.psu_feedback)
        self.assertGreater(b.psu_pair[0], 2100)
        self.assertLess(b.psu_pair[1], 1)
        b.rc = False
        step()
        self.assertEqual(b.r.m.port[3], 0)

    def test_gain(self):
        a = read("an8-lcd")
        self.assertEqual(len(a), 222)
        self.assertEqual(len({x["build"] for x in a}), 37)
        for n in set(x["build"] for x in a):
            rows = [x for x in a if x["build"] == n and x["AN4"] == "100"]
            self.assertEqual(
                len(set(x["DISPLAY"] for x in rows)) > 1, n.endswith("pk1")
            )
            self.assertEqual(len(set(x["normal"] for x in rows)), 1)
        self.assertEqual(sum(bool(x["observed_reads"]) for x in read("an8")), 6)

    def test_alc(self):
        for n, mask in [("analog-loop", "2"), ("analog-loop2", "1")]:
            a = read(n)
            self.assertEqual(len(a), 555)
            for r in a:
                if r["ms"] == "900":
                    self.assertEqual(r["RG01"], mask)
                    self.assertEqual(
                        float(r["drive_W"]) < 60, r["mode"] != "Open cable"
                    )
                if r["ms"] == "1120":
                    self.assertEqual(int(r["AN0"]), 0)
                    self.assertGreater(int(r["AN8"]), 0)

    def test_capture(self):
        b = [r for r in read("duty") if r["duty"] == "75"]
        self.assertEqual(
            Counter((r["serviced"], r["values"]) for r in b),
            {("420", ""): 29, ("0", "0"): 6, ("420", "7500"): 2},
        )
        self.assertFalse(any(x["warning"] for x in read("rd9")))
        self.assertEqual(
            Counter(x["state"] for x in read("rd9-tx") if x["warning"]),
            {"edges": 2, "low": 2},
        )

    def test_coverage(self):
        models, data = inventory()
        self.assertEqual(len(models), 37)
        for rows in data.values():
            self.assertEqual(
                Counter(x[0] for x in rows),
                {"ADC": 32, "Pin": 200, "Expander": 64, "Peripheral": 42},
            )
        self.assertNotIn("/*DATA*/", (H / "coverage.html").read_text(encoding="utf8"))

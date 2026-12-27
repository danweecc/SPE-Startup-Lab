import unittest

from recovery_study import Contacts, Fixture, PathModel, Timing, bridges, crossing, gate
from shunt_study import Shunt


class Recovery(unittest.TestCase):
    def test_gate(self):
        tau, vi, vf = gate(0.5)
        self.assertAlmostEqual(tau, 0.16003, 5)
        self.assertLess(vi, 0)
        self.assertAlmostEqual(crossing(0.5, 2), 0.43052, 5)
        self.assertIsNone(crossing(0.5, 3))

    def test_delay_restart(self):
        r = [0, 0, 0, 1, 0, 1, 1, 2, 4, 2, 49, 95, 3, 0, 1, 0]
        m = PathModel(Fixture(recovery_ms=1, decay=0), Timing(0, 0))
        self.assertEqual(m.step(r)["pa"], 0)
        r[1] = 1
        m.step(r)
        r[1] = 0
        self.assertEqual([m.step(r)["pa"] for _ in range(3)], [0, 0, 400])
        r[12] = 0
        self.assertEqual(m.step(r)["pa"], 0)

    def test_distribution(self):
        c = Contacts(Timing(0, 0))
        for mask in range(4):
            c.set(0, "SIDE0", mask & 1)
            c.set(0, "SIDE1", mask & 2)
            c.set(0, "C5", True)
            c.set(0, "L4", True)
            c.advance(0)
            p, r, q, s = bridges(c, 7140, 75 - 30j, 10)
            self.assertAlmostEqual(p - r, q - s)
            self.assertGreaterEqual(s, 0)
        self.assertEqual(bridges(c, 7140, 50, 10, False), (10, 0, 0, 0))
        self.assertEqual(bridges(c, 7140, 50, 10, True, False), (10, 10, 0, 0))

    def test_motion(self):
        for k, expected in [
            ("paired", "insert"),
            ("duplicate", "direct"),
            ("skew", "open"),
        ]:
            s = Shunt(k)
            s.step(0, 256)
            self.assertEqual(s.step(5, 256), expected)
        self.assertEqual(Shunt("literal").step(0, 0), "open")

    def test_reject_negative(self):
        with self.assertRaises(ValueError):
            Fixture(recovery_ms=-1)

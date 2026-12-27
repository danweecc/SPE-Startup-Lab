import unittest

from alc_micro import Loop, error_stage, onset, passive, reference
from rf_path import Fixture, PathModel


class Analog(unittest.TestCase):
    def test_onset(self):
        for n in (0, 76, 78, 135, 255):
            self.assertAlmostEqual(error_stage(1.5 * (onset(n) / 50) ** 0.5, n), 0.6)
        self.assertGreater(reference(78), reference(76))
        self.assertGreater(onset(76), 8)

    def test_open(self):
        a = Loop()
        a.drive = 65
        for _ in range(2000):
            a.step(65, 76, False)
        self.assertEqual(a.drive, 65)
        self.assertGreater(a.negative, 0)

    def test_pep(self):
        a = Loop()
        a.drive = 8
        a.step(8, 76)
        a.drive = 0
        for _ in range(2000):
            a.step(0, 76)
        self.assertLess(a.det, 0.001)
        self.assertGreater(a.pep, 0.55)
        self.assertEqual(a.negative, 0)

    def test_memory(self):
        a = Loop()
        a.drive = 65
        for _ in range(500):
            a.step(65, 76)
        a.drive = 0
        for _ in range(2000):
            a.step(0, 76)
        self.assertGreater(a.negative, 0.1)

    def test_isolation(self):
        self.assertEqual(passive(7140, crss=0), 0)
        self.assertGreater(passive(7140, turns=0.25, crss=0), 0)
        self.assertGreater(passive(28000), passive(7100))
        with self.assertRaises(ValueError):
            Fixture(off_ratio=1.01)

    def test_passive_branch(self):
        m = PathModel(Fixture(off_ratio=0.02))
        r = [0, 1, 0, 1, 0, 1, 1, 2, 4, 2, 76, 0, 3, 0, 1, 0]
        for _ in range(30):
            m.step(r)
        self.assertAlmostEqual(m.state["pa"], 0.16)
        self.assertFalse(m.state["bias"])
        self.assertEqual(m.step(r, False)["pa"], 0)

    def test_no_action(self):
        for n in (76, 78):
            m = Loop()
            m.drive = 8
            for _ in range(2000):
                m.step(8, n)
            self.assertEqual(m.drive, 8)
            self.assertEqual(m.negative, 0)

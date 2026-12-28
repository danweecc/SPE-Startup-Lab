import unittest

from comparators import DRIVE, Comparators
from pa_supply import Settings, configure, profiles
from rsp import MODULES
from test_pa_supply import fixture


class Modules(unittest.TestCase):
    def test_modules(self):
        count = 0
        for sha, info in profiles().items():
            count += len(info["files"])
            for name, spec in MODULES.items():
                for continuous in [False, True] if spec.amps > 60 else [False]:
                    r = fixture(info, sha)
                    b = r.board
                    b.limit = 90
                    r.m.lines[5] = r.p.lines[6] = 0
                    if info["codes"]:
                        r.m.pots[1] = info["codes"][-1]
                    configure(
                        b,
                        Settings(
                            info["volts"],
                            info["codes"],
                            module=name,
                            continuous_limit=continuous,
                        ),
                    )
                    q = b.pa_model

                    def advance(ms):
                        r.delta = ms * 36000
                        q.step(b)

                    advance(spec.setup)
                    self.assertEqual(q.rail, 0)
                    advance(spec.rise)
                    self.assertTrue(q.dc_ok)
                    self.assertAlmostEqual(q.rail, 48)
                    q.draw(b, 5000)
                    self.assertAlmostEqual(b.amps, spec.amps)
                    advance(4999)
                    self.assertTrue(q.enabled)
                    q.draw(b, 5000)
                    advance(1)
                    self.assertEqual(q.enabled, continuous)
                    r.p.lines[5] ^= 1
                    advance(50)
                    r.p.lines[5] ^= 1
                    advance(50)
                    self.assertEqual(q.enabled, continuous)
                    b.pa = False
                    advance(11)
                    self.assertFalse(q.enabled)
                    b.pa = True
                    advance(spec.setup + spec.rise)
                    self.assertTrue(q.dc_ok)
                    b.pa = False
                    advance(10)
                    self.assertTrue(q.enabled)
                    b.pa = True
                    q.rail = 58
                    advance(1)
                    self.assertEqual(q.latch_reason, "Overvoltage")
                    self.assertFalse(q.enabled)
        self.assertEqual(count, 37)

    def test_bias(self):
        for sha, info in profiles().items():
            r = fixture(info, sha)
            b = r.board
            b.analog = True
            b.comparators = c = Comparators(drive_delay_ms=3, pin_hold_ms=2)
            r.m.lines[5] = 0
            configure(b, Settings(info["volts"], info["codes"], rise=0))
            q = b.pa_model
            q.step(b)
            self.assertGreater(q.draw(b, 100), 0)
            for i in range(3):
                b.trip = c.step(1, True, True, 90, 1)
                self.assertEqual(DRIVE in b.trip, i == 2)
                self.assertEqual(q.draw(b, 100), 0)
                self.assertEqual(b.amps, 0)
                self.assertEqual(q.bias_block, "Comparator")
            b.trip = c.step(1, False, True, 0, 1)
            self.assertEqual(q.draw(b, 100), 0)
            self.assertEqual(q.bias_block, "Protection pin")
            b.trip = c.step(1, False, True, 0, 1)
            self.assertGreater(q.draw(b, 100), 0)

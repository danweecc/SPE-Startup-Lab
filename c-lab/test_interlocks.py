"""Protection flags, volatile trims and antenna memory in the continuous guests."""

import test_replay
from continuous_test import uart
from unified import transaction
import unittest


class Interlocks(unittest.TestCase):
    setUp = test_replay.Replay.setUp
    pair = test_replay.Replay.pair
    cmd = test_replay.Replay.cmd

    def test_forced(self):
        for i, (kind, trip, code) in enumerate(
            [("drive", 1, b"D"), ("swr", 2, b"S"), ("protect", 3, b"D")]
        ):
            r = self.pair(i)
            self.cmd(r, "fault", kind=kind)
            if trip != 3:
                self.assertEqual((r.mode, r.info()["trip"]), ("HOLD", 0))
                self.cmd(r, "fault", kind="release")
                r.advance(100)
                self.cmd(r, "operate")
                self.cmd(r, "ptt", on=True)
                self.assertEqual(r.mode, "TX")
                self.cmd(r, "fault", kind=kind)
            self.assertEqual((r.mode, r.info()["trip"]), ("FAULT", trip))
            self.assertEqual(uart(r, 144)[69:70], code)
            self.cmd(r, "fault", kind="release")
            self.assertEqual(r.info()["trip"], trip)
            r.reset()
            self.assertEqual(r.info()["trip"], 0)

    def test_analog(self):
        for i, (z, watts, trip) in enumerate([(50, 86, 1), (175, 5, 2), (175, 86, 3)]):
            r = self.pair(i)
            r.load = complex(z, 0)
            self.cmd(
                r, "pa", drive=watts, on=True, temp=25, cooling=0.5, comparators=True
            )
            self.cmd(r, "operate")
            r.p.port[5] = 0
            observed = False
            for _ in range(80):
                r.step()
                if r.pa.output["analog_inhibit"]:
                    observed = True
                    self.assertEqual(
                        (r.pa.output["watts"], r.pa.output["bias"]), (0, False)
                    )
            self.assertTrue(observed)
            self.assertEqual((r.mode, r.info()["trip"]), ("FAULT", trip))
            self.assertEqual(r.snapshot[1], 0)

    def test_bias_before_cpu_pin(self):
        # Artificial delay separates the diode branch from the Schmitt input.
        r = self.pair()
        self.cmd(r, "pa", drive=8, on=True, temp=25, cooling=0.5, comparators=True)
        r.load = 50 + 0j
        self.cmd(r, "operate")
        self.cmd(r, "ptt", on=True)
        r.advance(1500)
        self.assertTrue(r.pa.output["bias"])
        self.assertGreater(r.pa.output["watts"], 0)
        r.pa.trips.drive_delay_ms = 4
        r.pa.drive = 86
        r.step()
        self.assertTrue(r.pa.output["analog_inhibit"])
        self.assertFalse(r.pa.output["bias"])
        self.assertEqual(r.pa.output["watts"], 0)
        self.assertFalse(r.info()["pw_in_prot"])
        self.assertEqual(r.info()["trip"], 0)
        r.advance(12)
        self.assertEqual((r.mode, r.info()["trip"]), ("FAULT", 1))

    def test_readonly(self):
        r = self.pair()
        from unified import Unified

        r = Unified(r.path, False)
        r.frequency(14050)
        r.advance(120)
        for k in (4, 6, 8):
            uart(r, k)
            r.advance(150)
        self.cmd(r, "ptt", on=True)
        uart(r, 9)
        self.assertEqual(transaction(r.path)[1], 0)
        self.assertFalse(r.m.changes)

    def test_no_cross_save(self):
        r = self.pair()
        uart(r, 6)
        r.advance(100)
        with self.assertRaises(ValueError):
            self.cmd(r, "tune")
        r.frequency(7100)
        r.advance(110)
        self.assertFalse(r.get(116))
        with self.assertRaises(ValueError):
            self.cmd(r, "manual_save")
        self.assertEqual(transaction(r.path)[1], 0)

    def test_protected(self):
        r = self.pair()
        uart(r, 6)
        r.advance(110)
        r.m.adc[2:5] = [250, 0, 230]
        r.p.port[5] = 0
        r.advance(20)
        uart(r, 9)
        self.assertEqual((r.mode, r.snapshot[1]), ("FAULT", 0))

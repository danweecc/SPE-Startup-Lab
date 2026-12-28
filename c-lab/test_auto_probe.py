"""Build AUTO and PAGE_TEST first. No physical equipment."""
import unittest
from auto_probe import Pair, Probe, trial
from auto_abort import run
from auto_cold import run as cold
from auto_radio import run as radio


class AutonomousProbe(unittest.TestCase):
    def test_no_write_permission(self):
        r=Pair(1)
        plant=Probe(1,75+25j)
        r.advance(400,stimulus=plant)
        r.key(9)
        r.advance(140,stimulus=plant)
        self.assertFalse(plant.pulses or r.get(109) or r.m.changes)

    def test_absent_source(self):
        r=Pair(0,journal=True)
        r.advance(400)
        r.key(9)
        r.advance(180)
        self.assertTrue(r.m.report()['fault']&8)
        self.assertFalse(r.get(109) or r.m.lines[0]&8192 or r.m.changes)

    def test_fault_during_probe(self):
        for case in ('loss','drive','comparator','ptt'):
            with self.subTest(case=case):
                run((0,case))

    def test_noisy_recall(self):
        trial(25,True)

    def test_delayed_original_reply(self):
        radio(1,0,3)
        radio(1,0,4)

    def test_reset(self):
        cold(4)

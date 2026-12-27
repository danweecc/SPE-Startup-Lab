"""Offline monitor and replacement firmware checks."""

import unittest

import test_replay
from continuous_test import uart
from rf_path import Contacts, Fixture, Monitor, PathModel, PowerTail, Timing
from virtual_pa import VirtualPA


class PathChecks(unittest.TestCase):
    def setUp(self):
        self.row = [0, 0, 0, 1, 0, 1, 1, 2, 4, 2, 49, 95, 3, 0, 1, 0]

    def test_analog(self):
        m = PathModel()
        for _ in range(40):
            m.step(self.row)
        self.assertGreater(m.state["pa"], 300)
        first = m.step(self.row, swr=3)
        self.assertTrue(first["analog"])
        self.assertFalse(first["conditioned"])
        self.assertFalse(first["bias"])
        self.assertGreater(first["pa"], 0)
        for _ in range(4):
            m.step(self.row, swr=3)
        self.assertTrue(m.state["conditioned"])
        for _ in range(50):
            m.step(self.row, False, supply=False)
        self.assertLess(m.state["pa"], 0.1)
        self.assertLess(m.state["rail"], 1)
        self.assertFalse(m.state["analog"])

    def test_contacts(self):
        c = Contacts(Timing(5, 3, 1))
        m = Monitor(0.1)
        for t in range(8):
            c.advance(t)
            c.set(t, "L0", t > 0)
            m.sample(t, c, lambda k: 3 if t == 3 else 0)
        self.assertEqual(len(m.events), 1)
        x = m.events[0]
        self.assertEqual((x["command_w"], x["first_overlap"], x["settled"]), (0, 3, 7))

    def test_alc(self):
        actual = []
        for cable in ("Connected", "Slow radio", "Open cable"):
            m = PathModel(Fixture(cable=cable, drive=65))
            for _ in range(24):
                m.step(self.row)
            actual.append(m.state["drive"])
        self.assertLess(actual[0], actual[1])
        self.assertEqual(actual[1:], [65, 65])

    def test_bypass(self):
        m = PathModel()
        self.row[14] = self.row[5] = 0
        for _ in range(20):
            m.step(self.row)
        self.assertEqual((m.state["pa"], m.state["atu"]), (0, 8))

    def test_shunt_and_selector_mismatch(self):
        for shunt, expected in [
            ("insert", (8, 8)),
            ("direct", (0, 8)),
            ("open", (0, 0)),
        ]:
            m = PathModel(Fixture(shunt=shunt, decoder=True), Timing(0, 0))
            self.row[14] = self.row[5] = 0
            self.row[7] = 4 << 10
            state = m.step(self.row)
            self.assertEqual(m.contacts.bits("F", 7), 16)
            self.assertEqual((state["atu"], state["antenna"]), expected)
            self.row[5] = 1
            self.assertEqual(m.step(self.row)["meter"], 0)
            self.row[14] = 1
            self.assertGreater(m.step(self.row)["meter"], 0)
            self.row[7] = 7 << 10
            self.assertEqual(m.step(self.row)["meter"], 0)
            self.row[5] = 0
            self.assertEqual(m.step(self.row)["meter"], 0)

    def test_high_filter_bits(self):
        self.row[8] = 0x8000
        m = PathModel(timing=Timing(0, 0))
        m.step(self.row)
        self.assertEqual(m.contacts.bits("F", 16), 0x8000)

    def test_bad_fixture(self):
        with self.assertRaises(ValueError):
            Fixture(decay=-1)


class RouteChecks(unittest.TestCase):
    setUp = test_replay.Replay.setUp
    pair = test_replay.Replay.pair

    def test_delayed_tail(self):
        r = self.pair(7)
        r.rf_tail = PowerTail(7)
        r.pa = VirtualPA("sim.pk2", 8, 0.5, 25)
        r.advance(1000)
        uart(r, 13)
        r.p.port[5] = 0
        r.advance(120)
        self.assertGreater(r.rf_tail.watts, 300)
        r.rf_monitor.events.clear()
        r.p.port[5] = 4096
        r.frequency(7140)
        r.advance(40)
        self.assertGreater(r.rf_tail.watts, 0.1)
        self.assertFalse(r.rf_monitor.events)
        r.advance(150)
        self.assertTrue(r.rf_monitor.events)
        self.assertEqual(r.mode, "OPERATE")
        self.assertEqual(r.info()["overlap_count"], 0)
        self.assertFalse(r.info()["PA"])

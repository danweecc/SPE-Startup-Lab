"""Interrupt TX, timing, overload and stalled foreground regression tests."""

import unittest
import test_replay
from test_irq import pulse
from serial_stress import frame, check, queue, traffic, feed, symbols
from continuous import IO


class Serial(unittest.TestCase):
    setUp = test_replay.Replay.setUp
    pair = test_replay.Replay.pair

    def test_line(self):
        r = self.pair()
        m = r.m
        m.dispatch.baud[1] = 9600
        r.send(frame(144))
        r.advance(6)
        self.assertFalse(m.tx[1])
        r.advance(40)
        self.assertTrue(36 <= len(m.tx[1]) <= 40)
        r.advance(45)
        self.assertEqual(len(m.tx[1]), 76)
        self.assertEqual(queue(m, 1), (76, 76, 0, 76))
        self.assertFalse(m.c.get(IO + 0x81070) & 1024)
        n = m.irqs[32]
        r.advance(10)
        self.assertEqual(n, m.irqs[32])

    def test_preempt_tx(self):
        r = self.pair()
        d = r.m.dispatch
        d.at(symbols()["tx_handler"], lambda: pulse(r, 1))
        r.send(frame(128))
        r.advance(2)
        check(r.m.tx[1], 1)
        self.assertTrue(any(s == (32,) and v == 15 for s, v, _ in d.trace))
        self.assertEqual(r.protection_history()["interrupts"], [1, 0])

    def test_backpressure(self):
        r = self.pair()
        m = r.m
        m.dispatch.baud[1] = 9600
        for _ in range(6):
            m.rx[1].extend(frame(128))
            r.step()
        h, t, lost, peak = queue(m, 1)
        self.assertEqual((h, lost), (5 * 371, 1))
        self.assertLessEqual(peak, 2048)
        m.dispatch.baud[1] = 115200
        r.advance(170)
        self.assertEqual(len(m.tx[1]), 5 * 371)
        for i in range(5):
            check(m.tx[1][i * 371 : (i + 1) * 371], 1)
        self.assertEqual(r.mode, "FAULT")

    def test_export(self):
        r = self.pair()
        d = r.m.dispatch
        d.profile()
        r.send(frame(153))
        r.advance(4)
        data = r.m.tx[1]
        self.assertTrue(data.startswith(b"BAND,") and data.endswith(b"\nS"))
        self.assertEqual(data.count(10), 13)
        self.assertEqual(d.stats["over_budget"], 0)
        self.assertGreater(d.stats["peak_32"], 0)

    def test_watchdogs(self):
        for i in (0, 1):
            r = self.pair(6 + i)
            m = (r.m, r.p)[i]
            n = m.irqs[0]
            m.dispatch.stalled = True
            r.advance(4.5)
            self.assertFalse(m.dispatch.watchdog)
            r.advance(0.5)
            self.assertEqual(m.irqs[0], n + 10)
            self.assertTrue(m.dispatch.watchdog)
            self.assertEqual(r.mode, "FAULT")
            m.dispatch.stalled = False
            r.advance(5)
            self.assertEqual(r.mode, "FAULT")
            self.assertFalse(r.info()["PA"])
            r.reset()
            self.assertFalse(any(r.info()["watchdog"]))

    def test_wrap(self):
        r = self.pair(7)
        traffic(r)
        for j in range(640):
            feed(r, j)
            r.step()
        r.advance(42)
        check(r.m.tx[1], 16)
        self.assertEqual(queue(r.m, 1)[:3], (3576, 3576, 0))
        self.assertEqual(r.p.tx[1], b"IF;IF;")
        self.assertEqual(queue(r.p, 1)[:3], (6, 6, 0))
        self.assertEqual((r.get(35), r.get(36)), (14060, 7140))

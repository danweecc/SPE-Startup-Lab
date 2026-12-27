"""Virtual CPU1 interrupt integration, including real MIPS ISR entry and ERET."""

import unittest
import test_replay
from continuous import IO, PC

EXT = 0x88000
IEC = IO + 0x81060
IFS = IO + 0x81030
INTCON = IO + 0x81000


def set_lines(r, mask):
    r.forced = mask
    r.apply_pins()


def pulse(r, bits):
    set_lines(r, bits)
    set_lines(r, 0)


class IRQ(unittest.TestCase):
    setUp = test_replay.Replay.setUp
    pair = test_replay.Replay.pair
    cmd = test_replay.Replay.cmd

    def test_short_during_tx(self):
        r = self.pair()
        self.cmd(r, "operate")
        self.cmd(r, "ptt", on=True)
        pulse(r, 3)
        self.assertEqual(r.m.c.get(IFS) & EXT, EXT)
        r.step()
        self.assertEqual(r.m.c.get(IFS) & EXT, 0)
        self.assertEqual((r.mode, r.get(115)), ("FAULT", 3))
        hist = r.protection_history()
        self.assertEqual(hist["interrupts"], [1, 1])
        self.assertTrue(
            all(
                e["duration"] == 0
                and e["irq"]
                and e["mode"] == "TX"
                and e["khz"] == 14050
                for e in hist["events"]
            )
        )
        self.assertFalse(r.info()["PA"])

    def test_search_abort(self):
        r = self.pair()
        self.cmd(r, "tune")
        self.assertEqual(r.mode, "TUNING")
        self.cmd(r, "fault", kind="swr_pulse")
        self.assertEqual((r.mode, r.get(115), r.get(109)), ("FAULT", 2, 0))
        self.assertEqual(r.protection_history()["events"][0]["mode"], "TUNING")
        self.assertEqual(r.snapshot[1], 0)
        self.assertFalse(r.m.changes)

    def test_priority_and_mask(self):
        r = self.pair()
        m = r.m
        order = []
        execute = m.execute

        def run(n):
            if m.active:
                order.append(m.u.reg_read(PC) & 0xFFFF)
            execute(n)

        m.execute = run
        pulse(r, 3)
        r.step()
        self.assertEqual(order, [0x460, 0x3E0, 0x200])
        order.clear()
        m.c.put(IEC, m.c.get(IEC) & ~0x8000)
        pulse(r, 3)
        r.step()
        self.assertEqual(order, [0x460, 0x200])
        self.assertEqual(m.c.get(IFS) & EXT, 0x8000)
        m.c.put(IEC, m.c.get(IEC) | 0x8000)
        r.step()
        self.assertEqual(m.irqs[15], 2)
        self.assertEqual(m.c.get(IFS) & EXT, 0)

    def test_pulse_does_not_release_comparator(self):
        r = self.pair()
        r.apply_pins(2)
        r.step()
        pulse(r, 1)
        self.assertFalse(r.m.port[0] & 0x8000)
        r.step()
        self.assertEqual(r.protection_history()["interrupts"], [1, 1])

    def test_rising(self):
        r = self.pair()
        r.m.c.put(INTCON, 8)
        set_lines(r, 1)
        self.assertFalse(r.m.c.get(IFS) & EXT)
        set_lines(r, 0)
        self.assertEqual(r.m.c.get(IFS) & EXT, 0x8000)

    def test_held_at_rearm(self):
        r = self.pair()
        set_lines(r, 2)
        r.m.c.put(IFS, 0)
        r.advance(12)
        self.assertEqual(r.mode, "HOLD")
        self.assertIsNone(r.protection_history()["events"][0]["duration"])
        set_lines(r, 0)
        r.step()
        h = r.protection_history()
        self.assertEqual(h["interrupts"], [0, 0])
        self.assertEqual(h["events"][0]["duration"], 12)
        self.assertFalse(h["events"][0]["irq"])

    def test_ipl(self):
        r = self.pair()
        cp = r.m.cp
        cp[12, 0] |= 6 << 10
        pulse(r, 1)
        r.step()
        self.assertEqual(r.m.irqs[15], 0)
        cp[12, 0] &= ~(63 << 10)
        r.step()
        self.assertEqual(r.m.irqs[15], 1)

    def test_storm(self):
        r = self.pair()
        before = r.m.irqs[0]
        for j in range(64):
            pulse(r, 3)
            pulse(r, 3)
            r.step()
        h = r.protection_history()
        self.assertEqual(h["interrupts"], [64, 64])
        self.assertEqual(h["count"], 128)
        self.assertEqual([x["seq"] for x in h["events"]], list(range(113, 129)))
        self.assertEqual(r.m.irqs[0], before + 64)
        self.assertFalse(r.m.changes)
        r.reset()
        self.assertEqual(r.protection_history()["count"], 0)

    def test_no_lcd_during_isr(self):
        r = self.pair()
        m = r.m
        # Count display writes on both sides of each guest execution.
        execute = m.execute
        work = []

        def run(n):
            start = m.writes
            execute(n)
            if m.active:
                self.assertEqual(start, m.writes)
            elif m.writes != start:
                work.append(m.writes)

        m.execute = run
        pulse(r, 3)
        r.advance(5)
        self.assertTrue(work)

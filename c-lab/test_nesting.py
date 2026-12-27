"""Preempt the replacement MIPS guests at real instruction addresses."""

import unittest
import test_replay
from test_irq import pulse, IFS, IO, EXT
from phase_replay import symbols, monitor
from continuous import BASE, PC
from unicorn.mips_const import UC_MIPS_REG_SP


class Nesting(unittest.TestCase):
    setUp = test_replay.Replay.setUp
    pair = test_replay.Replay.pair

    def test_before_and_after(self):
        for site, count in [("protection_edge", 1), ("irq_ack_done", 2)]:
            r = self.pair(count)
            d = r.m.dispatch
            d.at(symbols()[site], lambda: pulse(r, 1))
            pulse(r, 1)
            r.step()
            self.assertEqual(d.stats["depth"], 1)
            h = r.protection_history()
            self.assertEqual(h["interrupts"], [count, 0])
            self.assertEqual(h["count"], count)
            self.assertFalse(r.m.c.get(IFS) & EXT)

    def test_equal_and_higher(self):
        for pri in (6, 7):
            r = self.pair(pri)
            m = r.m
            d = m.dispatch
            address = IO + 0x810D0
            m.c.put(address, (pri * 4 + 1) << 24)
            d.at(symbols()["irq_ack_done"], lambda: pulse(r, 2))
            pulse(r, 1)
            r.step()
            self.assertEqual(r.protection_history()["interrupts"], [1, 1])
            parent = [s for s, v, _ in d.trace if v == 19]
            self.assertEqual(parent, [(15,) if pri == 7 else ()])

    def test_prologue(self):
        r = self.pair()
        d = r.m.dispatch
        d.at(BASE + 0x200, lambda: pulse(r, 2))
        r.step()
        self.assertEqual(list(d.trace)[-1][:2], ((0,), 19))
        self.assertEqual(r.m.cp[12, 0], 1)

    def test_resume(self):
        r = self.pair()
        m = r.m
        d = m.dispatch
        sp = m.u.reg_read(UC_MIPS_REG_SP)
        packet = bytes([85] * 3 + [1, 144, 144])
        before = len(m.tx[1])
        d.at(symbols()["on_timer"], lambda: m.rx[1].extend(packet))
        d.at(symbols()["rx_handler"], lambda: pulse(r, 1))
        r.step()
        self.assertEqual(
            [entry for entry in d.trace if entry[0]][-2:],
            [((0,), 32, symbols()["on_timer"]), ((0, 32), 15, symbols()["rx_handler"])],
        )
        self.assertEqual(m.u.reg_read(UC_MIPS_REG_SP), sp)
        self.assertEqual(m.u.reg_read(PC), BASE + 0x1100)
        self.assertEqual(len(m.tx[1]) - before, 76)
        self.assertEqual(m.cp[12, 0], 1)
        self.assertFalse(m.rx[1])

    def test_foreground(self):
        r = self.pair()
        m = r.m
        d = m.dispatch
        d.at(symbols()["lcd_flush"], lambda: pulse(r, 3))
        r.step()
        self.assertEqual(m.irqs[19], 1)
        self.assertEqual(d.stats["preempt"], 2)
        r.step()
        self.assertEqual(r.mode, "FAULT")
        self.assertFalse(m.changes)

    def test_pending_limit(self):
        r = self.pair()
        m = r.m
        d = m.dispatch
        d.limit = 2
        pulse(r, 3)
        r.step()
        self.assertEqual(m.c.get(IFS) & 1, 1)
        self.assertGreater(d.stats["saturated"], 0)
        r.step()
        self.assertEqual(r.mode, "FAULT")
        self.assertEqual(r.protection_history()["count"], 2)

    def test_repeated_edges(self):
        r = self.pair()
        m = r.m
        d = m.dispatch
        for _ in range(35):
            d.at(symbols()["irq_ack_done"], lambda: pulse(r, 1))
        pulse(r, 1)
        r.step()
        self.assertEqual(m.irqs[15], 32)
        self.assertEqual(m.c.get(IFS) & EXT, 1 << 15)
        r.step()
        self.assertEqual(m.irqs[15], 36)
        self.assertEqual(r.mode, "FAULT")
        h = r.protection_history()
        self.assertEqual((h["count"], h["lost"]), (16, 20))
        self.assertEqual(h["interrupts"], [36, 0])
        self.assertFalse(r.get(115) & 2)
        self.assertEqual(d.stats["depth"], 1)

    def test_display_transfer(self):
        r = self.pair()
        m = r.m
        d = m.dispatch
        start = m.writes
        captured = []

        def probe():
            if m.writes > start:
                captured.append(m.writes)
                pulse(r, 1)
            else:
                d.after(12, probe)

        r.put(111, 12)
        d.profile()
        d.at(symbols()["lcd_flush"], lambda: d.after(1, probe))
        r.step()
        self.assertTrue(captured)
        self.assertLess(captured[0], m.writes)
        self.assertLessEqual(m.writes - start, 16)
        self.assertEqual(m.irqs[15], 1)
        self.assertFalse(m.args)
        r.advance(10)
        base = symbols()["display_bytes"] & 0xFFFF
        self.assertEqual(m.lcd[3200:3520], m.u.mem_read(base, 320))

    def test_timeline(self):
        r = self.pair()
        d = r.m.dispatch
        d.after(100, lambda: pulse(r, 1))
        d.after(100, lambda: pulse(r, 1))
        r.step()
        self.assertEqual(d.stats["preempt"], 1)
        self.assertGreater(d.stats["max_instructions"], 100)
        self.assertEqual(r.m.irqs[15], 1)

    def test_queues(self):
        r = self.pair()
        p = r.p
        for q in p.rx:
            q.extend(bytes(range(48)))
        r.advance(4)
        self.assertEqual([p.irqs[i] for i in [24, 32]], [3, 3])
        self.assertFalse(any(p.rx))
        for i in range(2):
            base = (symbols(2)["rings"] & 0xFFFF) + 140 * i
            self.assertEqual([p.c.get(base + j) for j in [0, 4, 8]], [48, 48, 0])

    def test_wrap(self):
        r = self.pair()
        m = r.m
        base = (symbols()["rings"] & 0xFFFF) + 140
        before = len(m.tx[1])
        # Each STATUS frame starts two bytes before the end of the array.
        for k in range(4):
            m.rx[1].extend(bytes(126 if k == 0 else 122))
            r.advance(5)
            m.rx[1].extend(bytes([85, 85, 85, 1, 144, 144]))
            r.step()
            self.assertEqual(len(m.tx[1]) - before, 76 * (k + 1))
            count = 132 + 128 * k
            self.assertEqual([m.c.get(base + j) for j in (0, 4, 8)], [count, count, 0])
        for k in range(20):
            for ch in range(2):
                r.p.rx[ch].extend(bytes((k * 8 + b + ch * 64) % 256 for b in range(8)))
            r.step()
        for ch in range(2):
            addr = (symbols(2)["rings"] & 0xFFFF) + 140 * ch
            data = r.p.u.mem_read(addr + 12, 128)
            self.assertEqual(
                data[32:] + data[:32],
                bytes((b + ch * 64) % 256 for b in range(32, 160)),
            )
            self.assertEqual([r.p.c.get(addr + j) for j in (0, 4, 8)], [160, 160, 0])

    def test_overrun_discards_partial_command(self):
        r = self.pair()
        m = r.m
        before = len(m.tx[1])
        m.rx[1].extend(bytes([85, 85, 85, 1, 144]))
        r.step()
        ie = IO + 0x81060
        m.c.put(ie, m.c.get(ie) & ~1)
        m.rx[1].extend(bytes([144]) * 144)
        r.advance(4.5)
        base = (symbols()["rings"] & 0xFFFF) + 140
        self.assertEqual([m.c.get(base + j) for j in (0, 4, 8)], [133, 5, 16])
        m.c.put(ie, m.c.get(ie) | 1)
        r.step()
        m.rx[1].append(144)
        r.step()
        self.assertEqual(len(m.tx[1]), before)
        self.assertEqual(r.mode, "FAULT")
        self.assertFalse(m.changes)

    def test_overflow(self):
        r = self.pair()
        r.m.rx[1].extend(bytes([85, 85, 85, 1, 144, 144]) * 70)
        r.advance(18)
        base = (symbols()["rings"] & 0xFFFF) + 140
        self.assertGreater(r.m.c.get(base + 8), 0)
        self.assertEqual(r.mode, "FAULT")
        self.assertFalse(r.m.changes)

    def test_deadlines(self):
        r = self.pair()
        monitor(r)
        r.advance(110)
        for m in [r.m, r.p]:
            d = m.dispatch
            for name, _ in d.due.values():
                self.assertGreater(d.stats[name], 0)
                self.assertFalse(d.stats[name + "_late"])
        r.m.cp[12, 0] = 0
        r.advance(2)
        self.assertGreater(r.m.dispatch.stats["spi_read_overdue"], 0)

"""Fault-injection checks on fresh private LAB databases only."""

import test_replay, unittest, subprocess, sys
from settings_store import update
from timed_board import Timing
from serial_stress import traffic, feed, check
from continuous import IO


class GuardTests(unittest.TestCase):
    setUp = test_replay.Replay.setUp
    pair = test_replay.Replay.pair

    def test_reset_under_ptt(self):
        for i, reason in enumerate(("brownout", "watchdog")):
            r = self.pair(6 + i)
            r.p.port[5] = 0
            r.m.ee[0x10400] ^= 1
            r.reset(reason)
            self.assertEqual(r.mode, "FAULT")
            self.assertFalse(r.info()["PA"])
            self.assertEqual(r.info()["reset_reason"], reason)
            self.assertEqual(bytes(r.m.ee), r.snapshot[2])
            r.p.port[5] = 4096
            r.advance(10)
            self.assertEqual(r.mode, "FAULT")
            r.reset()
            r.frequency(14060)
            r.advance(120)
            self.assertEqual(r.mode, "STANDBY")

    def test_interrupted_checkpoint(self):
        r = self.pair()
        initial = update(r.path)[:3]
        # The child exits after the INSERT while the database transaction is open.
        code = """
import sys,os
from unified import Path
from settings_store import update,save,session
p=Path(sys.argv[1])
i,n,data,_=update(p)
img=bytearray(data)
img[0x8109]^=16
with session(p) as db:
    save(db,i,n+1,bytes(img))
    os._exit(19)
"""
        child = subprocess.run([sys.executable, "-c", code, str(r.path)], timeout=30)
        self.assertEqual(child.returncode, 19)
        r.reset("brownout")
        self.assertEqual(update(r.path)[:3], initial)
        self.assertEqual(bytes(r.m.ee), initial[2])

    def test_fifo(self):
        r = self.pair()
        m = r.m
        m.timing = Timing(m)
        m.dispatch.baud[1] = 115200
        address = IO + 0x81070
        m.c.put(address, m.c.get(address) & ~512)
        m.dispatch.incoming[1].extend(range(24))
        r.advance(4)
        self.assertEqual(len(m.rx[1]), 8)
        self.assertEqual(m.timing.stats["rx_lost"], 16)
        m.c.put(address, m.c.get(address) | 512)
        r.advance(2)
        self.assertEqual(r.mode, "FAULT")
        self.assertFalse(m.timing.overrun[1])
        self.assertFalse(m.changes)

    def test_bus(self):
        r = self.pair(7)
        traffic(r)
        for cpu in [r.m, r.p]:
            cpu.timing = Timing(cpu)
        r.frequency(7140)
        for j in range(240):
            feed(r, j)
            r.step()
        r.advance(40)
        check(r.m.tx[1], 6)
        self.assertTrue(r.p.timing.stats["spi_ticks"])
        self.assertTrue(r.m.timing.stats["adc_wait"])
        self.assertGreaterEqual(r.m.timing.stats["i2c_max_delay"], 2430)
        self.assertFalse(r.m.timing.stats["rx_lost"])
        self.assertEqual(r.m.state, "READY")
        self.assertEqual(r.mode, "STANDBY")
        self.assertEqual(r.info()["slot"], 60)

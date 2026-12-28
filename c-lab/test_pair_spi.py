"""Full-frame replacement bus and firmware recovery tests."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from warm_matrix import fixture,frame
from lab import IO
from pair_spi import PairSPI


class Wire(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.r=fixture(7,Path(tmp.name)/"wire",True,32,True)

    def test_exchange(self):
        r=self.r
        m,p=r.m,r.p
        # Start with no queued words. Delay the master's final clock.
        bus=PairSPI()
        bus.bind(m,p)
        m.spi.clear()
        p.spi.clear()
        bus.delay=18000
        bus.io(m,0x5a20,False,123)
        bus.advance(36000)
        self.assertFalse(p.spi)
        bus.io(p,0x5a20,False,456)
        bus.advance(18000+594-1)
        self.assertFalse(m.spi or p.spi)
        bus.advance(1)
        self.assertEqual(m.spi.popleft(),456)
        self.assertEqual(p.spi.popleft(),123)
        bus.drop_next=True
        bus.io(p,0x5a20,False,99)
        bus.advance(36000)
        self.assertFalse(m.spi or p.spi)

    def test_overflow(self):
        r=self.r
        r.m.dispatch.stalled=True
        r.advance(2)
        self.assertTrue(r.wire.overrun[0])
        r.m.dispatch.stalled=False
        r.advance(10)
        self.assertEqual(r.mode,"FAULT")
        self.assertGreater(r.wire.stats["clear1"],0)
        self.assertFalse(any(r.wdt_trips))

    def test_missing_clocks(self):
        r=self.r
        r.ack_stuck=True
        r.advance(20)
        self.assertEqual(r.mode,"FAULT")
        self.assertFalse(any(r.wdt_trips))

    def test_warm(self):
        r=self.r
        r.send(frame(10)+frame(0xa6))
        r.advance(2100)
        self.assertEqual([e[1] for e in r.reset_events],[1,2])
        self.assertEqual(r.mode,"STANDBY")
        self.assertTrue(r.get(943))
        self.assertEqual(r.board_status()["mask"],3)

    def test_repeat_without_host_counter(self):
        r=self.r
        for i in (1,2):
            r.wdt_trips=[0,0]
            r.m.halted=True
            r.advance(80)
            self.assertEqual(r.m.c.get(0xa4),i)
            self.assertEqual(bool(r.m.report()["fault"]&256),i==2)
            self.assertTrue(r.m.c.get(IO+0xf600)&16)
            self.assertFalse(r.recovery_failed)

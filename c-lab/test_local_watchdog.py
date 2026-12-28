"""Local watchdog, continued inhibition and independent bus timing."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from warm_matrix import fixture
from serial_config import Local, Link, request, crc
from settings import transaction


class Watchdog(unittest.TestCase):
    def setUp(self):
        tmp=TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path=Path(tmp.name)/"lab"
        self.r=fixture(7,self.path,True,32)

    def test_both(self):
        r=self.r
        r.m.halted=r.p.halted=True
        r.advance(31.5)
        self.assertEqual(r.wdt_trips,[0,0])
        r.advance(50)
        self.assertEqual(r.wdt_trips,[1,1])
        self.assertEqual(r.mode,"FAULT")
        self.assertTrue(all(m.report()["fault"]&128 for m in (r.m,r.p)))
        self.assertTrue(all(m.wdt_feeds for m in (r.m,r.p)))
        self.assertEqual(r.board_status()["mask"],3)
        self.assertFalse(r.recovery_failed)

    def test_repeat_and_manual_reset(self):
        r=self.r
        r.p.halted=True
        r.advance(55)
        self.assertEqual(r.mode,"FAULT")
        r.p.halted=True
        r.advance(55)
        self.assertFalse(r.recovery_failed)
        self.assertEqual(r.p.report()["fault"]&384,384)
        self.assertEqual(r.p.c.get(0xa4),2)
        self.assertGreater(r.p.wdt_feeds,0)
        self.assertEqual(r.wdt_trips,[0,2])
        r.reset("manual")
        r.frequency(7100)
        r.advance(150)
        self.assertEqual(r.wdt_trips,[0,0])
        self.assertEqual(r.mode,"STANDBY")

    def test_page(self):
        r=self.r
        old=transaction(self.path)[2]
        l=Link(Local(r))
        data=bytes([127,25,66])*40
        off=l.size-len(data)
        l.rpc(2,off,len(data).to_bytes(2,"little"))
        for j in range(0,len(data),60):
            l.rpc(3,off+j,data[j:j+60])
        r.send(request(4,l.key,l.size,crc(data)))
        for _ in range(3000):
            r.step()
            if r.pages.stats["target"] and r.pages.pending and r.pages.pending[1]<262144:
                break
        else:
            self.fail("expected pending target page")
        r.m.halted=True
        r.advance(120)
        self.assertFalse(r.recovery_failed,r.notice)
        self.assertEqual(r.wdt_trips,[1,0])
        self.assertEqual(r.mode,"FAULT")
        self.assertEqual(transaction(self.path)[2],old)
        self.assertEqual(bytes(r.m.ee),old)

    def test_final_clock(self):
        r=self.r
        for brg in (0,8,124):
            from lab import IO
            r.p.c.put(IO+0x5a30,brg)
            x=r.p.ack_frame
            x.start(r.p,12345)
            count=len(r.m.spi)
            x.advance(66*(1+brg)-1,False)
            self.assertTrue(x.busy)
            self.assertEqual(len(r.m.spi),count)
            x.advance(1,False)
            self.assertFalse(x.busy)
            self.assertEqual(r.m.spi.pop(),12345)

"""AUTO Full bus behaviour. Build both AUTO guests before running."""
import unittest
import build
from async_reset import Hold
from cycle_model import workload
from power_cuts import outside


class AsyncStorage(unittest.TestCase):
    def test_no_direct_drivers(self):
        for target in ('1auto','1graphic','1page'):
            with build.image_file(target).open('rb') as f:
                names={s.name for s in build.ELFFile(f).get_section_by_name('.symtab').iter_symbols()}
                self.assertIn('pump_io',names)
                self.assertFalse(names & {'receive_bytes','wait_bus','bench_write','atu_write','change'})

    def test_missing_ack_and_timeout(self):
        for stuck in (True,False):
            with self.subTest(stuck=stuck):
                r=workload(7,96)
                r.m.storage.stuck=stuck
                r.m.ee_absent=not stuck
                r.advance(160)
                self.assertTrue(r.m.report()['fault']&32)
                self.assertFalse(r.get(132) or r.contacts() or r.m.changes)
                self.assertTrue(r.m.lines[5]&2)

    def test_protection_during_busy(self):
        r=workload(7,96)
        for _ in range(100):
            r.advance(1)
            if len(r.m.storage.frame)>5:break
        self.assertGreater(len(r.m.storage.frame),5)
        count=r.m.wdt_feeds
        r.m.storage.stuck=True
        r.m.port[0]&=~0xc000
        r.advance(2)
        self.assertTrue(r.m.report()['fault']&8)
        self.assertTrue(r.m.lines[5]&2)
        r.advance(80)
        self.assertTrue(r.m.report()['fault']&32)
        self.assertGreater(r.m.wdt_feeds,count)
        self.assertEqual(outside(bytes(r.m.ee)),outside(bytes(r.base)))
        self.assertFalse(r.contacts() or r.get(132))

    def test_quiet_must_be_contiguous(self):
        for peak in (False,True):
            h=Hold(peak)
            for t in range(4):h.sample(t/2,1,0,0,0)
            h.sample(2,1,0,1,0)
            for t in range(5,18):h.sample(t/2,1,0,0,1)
            if peak:
                self.assertIsNone(h.first)
                for t in range(18,32):h.sample(t/2,1,0,0,0)
                self.assertEqual(h.first,14)
            else:self.assertEqual(h.first,7.5)
            self.assertFalse(h.exposed)

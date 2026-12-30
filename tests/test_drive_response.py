"""Offline checks. PYTHONPATH=simulator, no firmware files needed."""
import csv
import unittest
from collections import Counter, deque
from pathlib import Path
from types import SimpleNamespace

from bias_path import bias_path
from comparators import Comparators, DRIVE
from continuous import IO
from flash import PF, stock_catalog
from timed_io import TimedIO, RecoveryBench
from t6963 import SAP1024B


def rows(name):
    folder = Path(__file__).resolve().parents[1] / 'hardware' / 'response-study'
    with (folder / (name + '.csv')).open() as f:
        return list(csv.DictReader(f))


class Responses(unittest.TestCase):
    def test_traces(self):
        cases = rows('drive')
        catalog = {str(x['id']): x['name'] for x in stock_catalog()[:38]}  # archived 38-build cohort
        self.assertEqual(len(catalog), 38)
        self.assertEqual(Counter(x['id'] for x in cases), Counter(dict.fromkeys(catalog, 4)))
        for i, name in catalog.items():
            a, b, c, d = [x for x in cases if x['id'] == i]
            self.assertEqual([x['pulse_ms'] for x in (a,b,c,d)], ['0','40','1800','1800'])
            self.assertEqual([x['name'] for x in (a,b,c,d)], [name] * 4)
            self.assertFalse(a['rf1_ms'] or b['rf1_ms'] or a['fault_ms'] or b['fault_ms'])
            self.assertTrue(b['read_pc'])
            for x in (c, d):
                self.assertEqual(float(x['fault_ms']) - float(x['armed_ms']), int(x['ticks']))
                self.assertLess(float(x['fault_ms']), float(x['rf1_ms']))
                self.assertEqual(x['sfr'], '0x86160')
                self.assertEqual(x['rise_ms'], x['rf1_ms'])
                self.assertTrue(x['write_pc'])

    def test_panel_and_recovery(self):
        lcd = rows('lcd-counter')
        resets = rows('recovery')
        self.assertEqual((len(lcd), len(resets)), (76, 38))
        for a, b, r in zip(lcd[::2], lcd[1::2], resets):
            self.assertEqual(a['name'], r['name'])
            self.assertEqual(a['name'], b['name'])
            self.assertEqual(a['reply_sha256'], b['reply_sha256'])
            self.assertGreater(int(b['tmr4_reads']), 0)
            self.assertEqual(r['irq'], r['reads'])
            self.assertEqual(r['edges'], r['reads'])
            self.assertEqual((r['nacks'], r['collisions']), ('2', '1'))
            self.assertEqual((r['reset1'], r['reset2']), ('1', '1'))
            self.assertEqual(r['reply_bytes'], '371')
            self.assertEqual((r['first_standby'], r['standby']), ('1', '1'))

    def test_comparator_independent_of_pin(self):
        # Synthetic 1 ms reporting delay. No assumption about real propagation.
        det = Comparators(drive_delay_ms=1)
        self.assertTrue(bias_path(True, det.inhibit, 50).positive)
        self.assertFalse(det.step(0.5, True, True, 90, 1))
        self.assertFalse(bias_path(True, det.inhibit, 50).positive)
        self.assertIn(DRIVE, det.step(0.5, True, True, 90, 1))
        det.step(1, True, True, 0, 1)
        self.assertTrue(bias_path(True, det.inhibit, 50).positive)
        self.assertFalse(bias_path(False, det.inhibit, 50).positive)

    def test_repeated_lcd_init_and_busy(self):
        lcd = SAP1024B()
        self.assertTrue(lcd.write(True, 0xa0))
        self.assertEqual(lcd.status(), 0)
        lcd.now = lcd.ready
        self.assertTrue(lcd.write(True, 0xa0))
        self.assertEqual(lcd.busy, 1)

    def test_uart_and_bus(self):
        regs = {}
        c = SimpleNamespace(rx=[deque(), deque()], tx=[[], []], bench_io=None,
                            flag=lambda *_: None, ee_absent=False,
                            c=SimpleNamespace(put=regs.__setitem__, get=lambda x: regs.get(x, 0)))
        b = TimedIO(c, 0, baud=10000, depth=2)
        b.send(b'ABC')
        b.advance(0.99)
        self.assertFalse(b.rx)
        b.advance(3)
        self.assertTrue(b.overrun)
        self.assertEqual(bytes(b.rx), b'AB')
        b.access(0x6214, False, 2)
        self.assertFalse(b.overrun)
        for i in range(3):
            b.access(0x6220, False, i)
        self.assertEqual(b.rejected, 1)
        b.advance(4)
        self.assertEqual(c.tx[1], [0])
        b.advance(5)
        self.assertEqual(c.tx[1], [0, 1])
        b.busy_until = 6
        self.assertTrue(b.access(0x5250, False, 160))
        b.advance(7)
        self.assertTrue(b.access(0x5250, False, 0))
        b.access(0x5208, False, 1)
        self.assertFalse(b.access(0x5250, False, 160))
        self.assertEqual(regs[IO + 0x5210], 0)

    def test_flash(self):
        rig = SimpleNamespace(time=0, images=(b'boot', b'boot'), m=None, p=None)
        b = RecoveryBench(rig)
        with self.assertRaises(ValueError):
            b.schedule(0, PF, b'xxxx')
        b.schedule(0, PF + 4096, b'test')
        rig.time = 4
        b.service()
        self.assertEqual(b.flash[0].pf[4096:4100], b'\xff'*4)
        rig.time = 5
        b.service()
        self.assertEqual(b.flash[0].pf[4096:4100], b'test')
        b.schedule(0, PF + 4096)
        rig.time = 10
        b.service()
        self.assertEqual(b.flash[0].pf[4096:4100], b'\xff'*4)


if __name__ == '__main__':
    unittest.main()

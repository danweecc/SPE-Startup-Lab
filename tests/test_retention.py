"""Firmware-free checks for the CPU1 retention and recovery experiments."""
import csv
from collections import deque
from pathlib import Path
from types import SimpleNamespace as NS
import unittest

from continuous import IO
from flash import stock_catalog
from timed_io import TimedIO
from transfer_retention import Transfer
from update_trials import release_key


def rows(name):
    folder = Path(__file__).resolve().parents[1]/'hardware/reset-retention'
    with (folder/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))


class Retention(unittest.TestCase):
    def test_pad_hypotheses(self):
        for mode, expected in [('high',26), ('low',3)]:
            path = Transfer(mode)
            path.sample(0,'Z',1)
            path.sample(23,'L',1)
            path.sample(27,'L',1)
            self.assertEqual(path.first(2), expected)
            self.assertIsNone(path.first(1))
        with self.assertRaises(ValueError):
            Transfer('unknown')

    def test_shift_and_fifo(self):
        regs = {}
        c = NS(rx=[deque(), deque()], tx=[[], []], bench_io=None,
               flag=lambda *_: None, c=NS(put=regs.__setitem__))
        port = TimedIO(c,0,baud=10000,depth=4,tx_shift=True)
        def status():
            port.access(0x6210, True, 0)
            return regs[IO+0x6210] & 0x300
        self.assertEqual(status(), 0x100)
        for n in range(6):
            port.access(0x6220, False, n)
        self.assertEqual((port.rejected,status()), (1,0x200))
        port.advance(1)
        self.assertEqual(status(),0)
        port.advance(4.99)
        self.assertEqual(status(),0)
        port.advance(5)
        self.assertEqual(status(),0x100)
        self.assertEqual(c.tx[1],list(range(5)))

    def test_stock(self):
        for group in ('stock','timing','update'):
            table = rows(group)
            self.assertEqual([int(r['id']) for r in table],list(range(45)))
            self.assertEqual([r.get('name',r.get('build')) for r in table],
                             [r['name'] for r in stock_catalog()])
        for r in rows('stock'):
            self.assertEqual((r['kin'],r['kout']), ('1','1'))
            self.assertEqual(r['held_word'],r['end_word'])
            self.assertFalse(r['kout_low_ms'] or r['kout_input_ms'])
            self.assertTrue(.5 <= float(r['low_ms']) <= .8)
        for r in rows('timing'):
            self.assertEqual((r['reply_bytes'],r['rx_lost'],r['tx_rejected']), ('371','0','0'))
            self.assertEqual((r['first_standby'],r['standby']), ('1','1'))
        for r in rows('update'):
            self.assertEqual(int(r['pages']),int(r['cpu1_pages'])+int(r['cpu2_pages']))
            self.assertEqual((int(r['cuts']),int(r['resumed']),int(r['rolled_back'])),
                             (3*int(r['pages']),)*3)
            self.assertEqual((r['sentinel_ok'],r['marker_blank'],r['reply_bytes']),('1','1','371'))
        labels = ['12_05_12_G.pk1','120512_I.pk1','120512_Jq.pk1']
        self.assertEqual(sorted(reversed(labels), key=release_key),labels)

    def test_auto(self):
        for group in ('journal','relays'):
            self.assertEqual([int(r['id']) for r in rows(group)],list(range(37)))
        for r in rows('relays'):
            self.assertEqual((r['k3_float_low_ms'],r['k3_float_high_ms']), ('3.0','26.0'))
            self.assertFalse(r['kout_low_ms'] or r['k15_edge_ms'])
        for r in rows('journal'):
            self.assertEqual([int(v) for v in list(r.values())[1:]], [2,0,2,0,3,33,3,33])
        identity = rows('identity')
        self.assertEqual(len(identity),144)
        self.assertEqual(len({(r['id'],r['identity']) for r in identity}),144)
        for r in identity:
            if r['identity'] in ('-1','255'):
                self.assertEqual(r['profile'],'declined')
            else:
                self.assertEqual((r['fault1'],r['fault2']),('0','0'))


if __name__ == '__main__':
    unittest.main()

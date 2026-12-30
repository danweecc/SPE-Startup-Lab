"""Offline checks for the 2K circuit hypothesis and cross-profile evidence."""
import csv
from pathlib import Path
import unittest

from coil_driver import Driver, Winding
from coil_sweep import cycle
from mx_timing import conversion_ticks, cycles_ns
from transfer_retention import Transfer


def rows(name):
    with (Path(__file__).resolve().parents[1]/'hardware/coil-study'/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))


class Coils(unittest.TestCase):
    def test_transients(self):
        for k in ('K3','K15'):
            up,down = cycle(k,Winding(),True)
            direct,release = cycle(k,Winding(),False)
            self.assertLess(up,direct)
            self.assertGreater(down,release)
            d = Driver(k,energized=True)
            d.on = False
            self.assertEqual(list(d.advance(2)),[])
            d.on = True
            self.assertEqual(list(d.advance(20)),[])
            with self.assertRaises(ValueError):
                list(d.advance(19))

    def test_separate_controls(self):
        for level in ('low','high'):
            t = Transfer(level,winding=Winding())
            t.sample(0,'Z',1)
            t.sample(20,'L',1)
            t.sample(35,'L',1)
            self.assertIsNone(t.first(1))
            self.assertAlmostEqual(t.first(2),7.865+(20 if level=='high' else 0),delta=.02)

    def test_clocks(self):
        self.assertEqual(conversion_ticks(0x1f0e,2),1290)
        self.assertEqual(conversion_ticks(0x1f0e,4),2580)
        self.assertEqual(cycles_ns(0x2e3,36000000),(445,473))
        with self.assertRaises(ValueError):
            conversion_ticks(0x8000,2)

    def test_evidence(self):
        peers = rows('peer')
        self.assertEqual(len(peers),45)
        self.assertEqual(sum(r['initial']=='1' for r in peers),41)
        self.assertTrue(all(r['levels']=='XL' and r['initial']==r['held']==r['final'] for r in peers))
        self.assertEqual(len(rows('rd6')),90)
        self.assertEqual(len(rows('guest')),142)
        for r in rows('guest'):
            self.assertEqual(r['fault']=='0',r['code']!='255' and r['case']=='revision')
        self.assertEqual(len(rows('reset')),148)
        self.assertEqual(len(rows('rail')),37)
        self.assertEqual(len(rows('timed')),37)
        for r in rows('timed'):
            self.assertTrue(all(int(r[k])>0 for k in ('frames','stores','an0_cpu1','an0_cpu2')))
            self.assertTrue(all(r[k]=='0' for k in ('early','pmp_overrun','spi_overflow','overrun1','overrun2')))
            self.assertEqual(r['ee_equal'],'1')


if __name__ == '__main__':
    unittest.main()

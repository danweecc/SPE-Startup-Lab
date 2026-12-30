"""Check the offline reset evidence without the proprietary images."""
import csv
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]/'hardware/reset-inputs'


def read(name):
    with (ROOT/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))


class Inputs(unittest.TestCase):
    def test_processors(self):
        config=read('config')
        self.assertEqual({int(r['id']) for r in config},set(range(45)))
        for r in config:
            self.assertFalse(int(r['cpu1_spi2con'],16)&32)
            self.assertTrue(int(r['cpu2_spi2con'],16)&32)
            self.assertGreater(int(r['cpu1_an4']),0)
            self.assertEqual(int(r['cpu2_an4'])>0,r['name'].endswith('.pk1'))

    def test_stock(self):
        data=read('inputs')
        self.assertEqual(len(data),180)
        masks={r['id']:r['masks'] for r in data if r['stage']=='keyed'}
        self.assertEqual(list(masks.values()).count('1'),41)
        for r in data:
            self.assertEqual(r['masks'],masks[r['id']])
            self.assertEqual(r['adc'],'0 1 2 3 4 5 8' if r['name'].endswith('.pk1') else '0 1 2 8')
            if r['stage']=='held':
                self.assertEqual(r['irq'],'0 31')
                self.assertEqual(r['AN0'],'100')
        pins=read('pins')
        self.assertEqual(len(pins),629)
        self.assertEqual({r['extracted_bits'] for r in pins},
                         {'RD12','RF12','RD14','RG15','RE0 RE1 RE2 RE3','RE4 RE5 RE6 RE7'})
        self.assertEqual(sum(int(r['reads']) for r in pins),
                         sum(int(r['hits']) for r in read('sites')))

    def test_auto(self):
        boots=read('boot')
        self.assertEqual(len(boots),111)
        for r in boots:
            self.assertEqual(r['levels'],'HLLHH')
            for latch,direction in [('rf1_set','rf1_out'),('rd67_clear','rd67_out'),('rg01_set','rg01_out')]:
                self.assertLess(int(r[latch],16),int(r[direction],16))
        resets=read('recheck')
        self.assertEqual(len(resets),37)
        self.assertTrue(all(float(r['mute_ms'])<=2.5 and r['ee_equal']=='1' for r in resets))
        alc=read('alc')
        self.assertEqual(len(alc),36)
        self.assertTrue(all(float(r['edge_W'])>0 for r in alc))


if __name__=='__main__':
    unittest.main()

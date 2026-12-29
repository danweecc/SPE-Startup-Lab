"""Check synthetic timing and published results without vendor firmware."""
import csv
import unittest
from pathlib import Path
from rf_guard import Exciter, scenario

ROOT=Path(__file__).resolve().parents[1]/'hardware'/'bounds-study'


def rows(name):
    with (ROOT/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))


class Qualification(unittest.TestCase):
    def test_stock(self):
        stock=rows('stock-route')
        self.assertCountEqual([r['build'] for r in stock],[r['build'] for r in rows('route')])
        self.assertEqual(sum(bool(r['L_us']) for r in stock),36)
        self.assertEqual(sum(r['mask7160']=='1' for r in stock),33)
        for r in stock:
            self.assertEqual(r['mask7140'],r['mask7160'])
            self.assertGreater(int(r['filter_us']),0)

    def test_deadline(self):
        after=rows('deadline')
        self.assertCountEqual([int(r['id']) for r in after],range(37))
        for r in after:
            self.assertEqual(r['cpu_elapsed'],'100')
            self.assertEqual(r['peer_ok'],r['samples'])
            self.assertEqual((r['source_ack'],r['source_quiet'],r['verify_steps']),('0','0','0'))

    def test_sensors(self):
        data=rows('sensors')
        self.assertCountEqual([int(r['id']) for r in data],range(37))
        for r in data:
            self.assertEqual((r['one_count_channels'],r['stalled_quiet'],r['fault']),('5','0','32'))
            self.assertGreater(int(r['moving_activity']),0)

    def test_radio(self):
        for mode in ('cat','cat_slow','cat_drop'):
            radio=scenario(mode)
            self.assertEqual(radio.step(0,True),8)
            samples=[]
            for _ in range(260):
                drive=radio.step(1,True)
                samples.append((drive,radio.ack))
            self.assertIn((0,False),samples)
            self.assertNotIn((8,True),samples)
            self.assertEqual(samples[199][1],mode=='cat')
            self.assertEqual(samples[-1][1],mode!='cat_drop')
            radio.step(0,False)
            self.assertFalse(radio.ack)

    def test_alc_is_not_ack(self):
        for mode in ('alc','slow','open'):
            radio=Exciter(mode,drive=40)
            levels=[radio.step(1,True) for _ in range(200)]
            self.assertFalse(radio.ack)
            self.assertGreater(min(levels),0)
            self.assertEqual(min(levels)==40,mode=='open')
            if mode=='slow':
                self.assertEqual(levels[:30],[40]*30)

    def test_matrix(self):
        data=rows('exciter-matrix')
        modes='cat cat_slow cat_drop long_tail alc open missing false_ack lost late_drive'.split()
        self.assertCountEqual([(int(r['id']),r['mode']) for r in data],
                              [(i,m) for i in range(37) for m in modes])
        for r in data:
            self.assertEqual(r['overlap'],'0')
            self.assertEqual(r['end'],'HOLD' if r['mode']=='cat' else 'FAULT')
            self.assertEqual(int(r['commands'])>0,r['mode']=='cat')

    def test_return(self):
        data=rows('return-rf')
        self.assertCountEqual([(int(r['id']),r['mode']) for r in data],
                              [(i,f'return_{n}') for i in range(37) for n in (1,3,7)])
        for r in data:
            self.assertEqual((r['end'],r['after_return']),('FAULT','0'))
            self.assertEqual(int(r['overlap'])>0,r['mode']!='return_7')

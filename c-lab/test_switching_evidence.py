"""Offline evidence checks. These never authorize switching."""
import csv
import unittest
from copy import deepcopy
from pathlib import Path
from analog_rf import AnalogRF

DATA=Path(__file__).resolve().parents[1]/'hardware'/'bounds-study'


def read(name):
    with (DATA/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))


class SwitchingEvidence(unittest.TestCase):
    def test_stock_edges(self):
        ref={r['build']:r for r in read('stock-route')}
        events=read('signals')
        pairs={(name,target) for name in ref for target in ('7160','14060')}
        self.assertEqual(len(pairs),74)
        self.assertCountEqual([(a['build'],a['target']) for a in read('alignment')],pairs)
        for name,target in pairs:
            group=[r for r in events if (r['build'],r['target'])==(name,target)]
            self.assertEqual((group[0]['us'],group[-1]['us']),('0','700000'))
            self.assertEqual({r['ALC_RG'] for r in group},{'2'})
            self.assertEqual({r['inhibit'] for r in group},{ref[name]['mask7160']})
            key='L' if target=='7160' else 'filter'
            first=next((r['us'] for r in group if key in r['event'].split('+')),'')
            self.assertEqual(first,ref[name][key+'_us'])
            self.assertEqual(sum('P0' in r['event'].split('+') for r in group),int(target=='14060'))

    def test_analog(self):
        rows=[r for r in read('alignment') if r['first_us']]
        self.assertEqual(len(rows),73)
        deltas=[int(r['P0_minus_first_us']) for r in rows if r['target']=='14060']
        self.assertEqual(sum(x<0 for x in deltas),13)
        self.assertEqual(sum(x>0 for x in deltas),24)
        self.assertTrue(all(float(r['min8_W'])==8 and 0<float(r['min40_W'])<=40 for r in rows))

    def test_observer_blind_spots(self):
        data=read('blind')
        cases='input_only input_only_stuck healthy input_stuck pa_open ant_gain all_blind blind_counter reported'.split()
        self.assertCountEqual([(int(r['id']),r['case']) for r in data],
                              [(i,k) for i in range(37) for k in cases])
        for r in data:
            # Regression for known ambiguity, not a desired permission.
            self.assertEqual(int(r['quiet'])>0,r['case'] in ('all_blind','input_only_stuck'))

    def test_channel(self):
        d=AnalogRF()
        d.channel(0,stuck=0)
        d.channel(1,disconnected=True,offset=3)
        d.channel(2,gain=.5)
        d.channel(8,stuck=1023)
        baseline=AnalogRF().step(90,1,.5,50,10)
        self.assertEqual(d.step(90,1,.5,50,10),[0,3,93,baseline[3],465,1023])
        d.channel(4,noise=5,seed=12)
        d.step(1,0,0,0,1)
        clone=deepcopy(d)
        self.assertEqual([d.step(1,0,0,0,1) for _ in range(10)],
                         [clone.step(1,0,0,0,1) for _ in range(10)])
        with self.assertRaises(ValueError):
            d.channel(5,stuck=0)
        with self.assertRaises(ValueError):
            d.channel(4,stuck=0,disconnected=True)

    def test_floor(self):
        data=read('floor')
        self.assertEqual(len(data),85)
        for case,pa,drive in [('nominal',50000,60),('half_gain',100000,250),('negative',100000,1000)]:
            for field,expected in [('PA_positive',pa),('input_positive',drive)]:
                self.assertEqual(min(int(r['uW']) for r in data if r['case']==case and r[field]=='200'),expected)

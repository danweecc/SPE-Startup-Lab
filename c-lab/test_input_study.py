"""CPU1 RF input evidence checks. No equipment or stock packages needed."""
import csv
from collections import Counter
from pathlib import Path
import unittest
from analog_rf import AnalogRF
from input_envelope import envelope,TAU_MS
from input_history import assess

HW=Path(__file__).resolve().parents[1]/'hardware'


def read(name):
    with (HW/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))


class InputStudy(unittest.TestCase):
    def test_counter(self):
        rows=read('bounds-study/counter-source')
        names={r['build'] for r in read('reset-study/pin-gates')}
        self.assertEqual(len(names),37)
        self.assertCountEqual([(r['build'],r['pulses'],r['AN4']) for r in rows],
                              [(b,p,a) for b in names for p in ('0','1') for a in ('0','100')])
        self.assertEqual(Counter(r['scale'] for r in rows),{'1':28,'2':120})
        for b in names:
            cases=[r for r in rows if r['build']==b]
            self.assertEqual(len({r['first_filter_us'] for r in cases if r['pulses']=='1'}),1)
            for r in cases:
                self.assertEqual(int(r['gate_low'])*int(r['scale']),16)
                self.assertEqual(r['scans'],'700')
                self.assertGreater(int(r['windows']),0)
                self.assertEqual(int(r['nonzero']),int(r['windows'])*int(r['pulses']))
                self.assertEqual(bool(r['first_filter_us']),r['pulses']=='1')

    def test_protection(self):
        pins=read('reset-study/pin-gates')
        self.assertEqual(sum(r['swr_gate']=='pin alone' for r in pins),14)
        self.assertEqual(sum(bool(r['swr_pin_rf1_ms']) for r in pins),15)
        self.assertTrue(all(r['drive_rf1_ms'] and r['swr_combined_rf1_ms'] for r in pins))
        self.assertEqual(Counter(r['case'] for r in read('pa-full')
                         if r['RF1_ms'] and r['case'] in ('SWR trip','Drive trip','combined')),
                         {'SWR trip':35,'Drive trip':37,'combined':37})

    def test_envelope(self):
        self.assertAlmostEqual(TAU_MS,.0463,places=4)
        self.assertEqual(AnalogRF().step(0,0,0,.000060,1)[4],1)
        d=AnalogRF()
        d.input_diode()
        self.assertEqual(d.step(0,0,0,.000060,1)[4],0)
        self.assertEqual(d.step(0,0,0,50,1)[4],465)
        self.assertGreater(d.step(0,0,0,0,40)[4],0)
        for current in (.1,1,5):
            for slope in (30,40,50):
                v=[envelope(w,current/1e6,slope/1000) for w in (0,.001,.01,1,50)]
                self.assertEqual(v,sorted(v))
                self.assertAlmostEqual(v[-1],1.5)
        with self.assertRaises(ValueError):
            d.input_diode(0)

    def test_history(self):
        rows=read('bounds-study/input-history')
        expected=dict(healthy='both active',carrier_ended='envelope only or decay',
                      counter_loss='envelope only or decay',an4_loss='counter only',
                      shared_loss='indeterminate',no_drive='indeterminate',
                      shared_with_output='other activity')
        self.assertCountEqual([(int(r['id']),r['case']) for r in rows],
                              [(i,k) for i in range(37) for k in expected])
        for r in rows:
            self.assertEqual(r['assessment'],expected[r['case']],r)
        self.assertEqual(assess([None]*80),'insufficient samples')

"""Firmware-free checks of the closed-loop fixture and interrupted updates."""
from collections import Counter
import csv
from pathlib import Path
import unittest
from unittest.mock import patch

from application_update import Update
from bias_loop import BiasLoop
from comparators import Comparators, DRIVE
from flash import PAGE, PF, Pair, stock_catalog


def rows(stem):
    path = Path(__file__).resolve().parents[1]/'hardware'/'response-study'/(stem+'.csv')
    with path.open() as f:
        return list(csv.DictReader(f))


class LoopTests(unittest.TestCase):
    def test_upstream_drive_survives_bias_cut(self):
        b = BiasLoop()
        d = Comparators()
        for _ in range(200):
            self.assertEqual(b.step(.5,d,90,12.96,1,True), 0)
            self.assertEqual(d.pins,{DRIVE})
        self.assertEqual((b.trips,b.returns), (1,0))

    def test_feedback_resolution(self):
        for step in (.01, .005, .0025, .001):
            b = BiasLoop(pin_ms=.25, substep_ms=step)
            b.amplitude = 1
            d = Comparators()
            for _ in range(400):
                b.step(.5,d,5,12.96,3,True)
                self.assertFalse(d.pins)
            self.assertTrue(300 <= b.trips <= 310)
            b.step(10,d,5,12.96,3,False)
            n = b.trips
            self.assertLess(b.step(1,d,5,12.96,3,False), 1e-6)
            self.assertEqual(n,b.trips)

    def test_stock(self):
        records = rows('loop')
        names = {x['name'] for x in stock_catalog()[:38]}  # archived 38-build cohort
        for case, trips in [('match',0), ('drive',38), ('swr',36), ('filtered',0),
                            ('held',0), ('long',0), ('slow',6), ('rising',0), ('rising_pin',36)]:
            group = [x for x in records if x['case']==case]
            self.assertEqual({x['name'] for x in group},names)
            self.assertEqual(len(group),38)
            self.assertEqual(sum(bool(x['rf1_ms']) for x in group),trips)
        windows = {x['name']:x for x in rows('boundary')}
        for x in rows('constants'):
            self.assertEqual(x['qualify_ms'],windows[x['name']]['timer_peak'])
            self.assertEqual(x['clear_ms'],windows[x['name']]['clear_ms'])

    def test_auto(self):
        trips = rows('auto-trips')
        self.assertEqual(Counter(x['release_ms'] for x in trips),{'51.0':37,'251.0':37})
        earlier = rows('auto-loop-before')
        blind = [x for x in earlier if x['case']=='rising']
        self.assertEqual(len(blind), 37)
        self.assertTrue(all(not x['rf1_ms'] and int(x['cuts'])>1 for x in blind))
        cases = rows('auto-loop')
        self.assertEqual(Counter(x['id'] for x in cases),{str(i):9 for i in range(37)})
        for row in cases:
            case = row['case']
            if case in ('match','one_bridge','brief','benign'):
                self.assertEqual((row['rf1_ms'],row['fault']),('','0'))
            elif case=='rising':
                self.assertTrue(0 < float(row['rf1_ms']) <= 8)
            else:
                self.assertEqual(row['rf1_ms'],'0.5')
            if case in ('filtered','rising'):
                self.assertEqual((row['swr'],row['fault']),('0','1032'))

    def test_full_updates(self):
        data = rows('full-update')
        self.assertEqual(len(data),38)
        for row in data:
            self.assertEqual(row['reply_bytes'],'371')
            for k in ('cuts','resumed','rolled_back'):
                self.assertEqual(int(row[k]),3*int(row['pages']))

    def test_partial_pair_never_admitted(self):
        pages = [(i, bytes([i+1])*PAGE if i%64==0 else bytes([255])*PAGE)
                 for i in (64,65,0,1)]
        chips = Pair((bytes(2*PAGE), bytes(2*PAGE)))
        with patch('application_update.profile', return_value={}), \
             patch('application_update.parse', return_value=pages):
            with self.assertRaises(ValueError):
                Update(chips,b'',[(1,PF,PF+1)])
            update = Update(chips,b'')
        self.assertFalse(update.program(cut=(2,512)))
        with self.assertRaises(ValueError):
            update.application()
        self.assertTrue(update.program())
        self.assertEqual(update.application()[0][:PAGE],pages[2][1])
        chips.chips[1].pf[-1] ^= 1
        with self.assertRaises(ValueError):
            update.application()
        chips.chips[1].pf[-1] ^= 1
        self.assertTrue(update.program(rollback=True))
        self.assertEqual(bytes(chips.chips[1].pf),update.before[1])
        with self.assertRaises(ValueError):
            update.application()


if __name__ == '__main__':
    unittest.main()

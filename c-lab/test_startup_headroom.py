"""Consistency checks for the published simulator evidence. No firmware required."""
import csv
from pathlib import Path
import unittest


def rows(table):
    path=Path(__file__).resolve().parents[1]/'hardware'/'headroom-study'/(table+'.csv')
    with path.open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


class StartupEvidence(unittest.TestCase):
    def matrix(self,table,key='id'):
        data=rows(table)
        self.assertEqual(sorted(int(r[key]) for r in data),list(range(37)))
        return data

    def test_reset_and_startup(self):
        resets={r['id']:int(r['after']) for r in self.matrix('reset')}
        for tick in ('0','96'):
            data=[r for r in rows('startup') if r['ticks_per_bit']==tick]
            self.assertEqual(sorted(int(r['id']) for r in data),list(range(37)))
            for r in data:
                self.assertEqual(int(r['reset_cycles']),resets[r['id']])
                self.assertTrue(0<int(r['reset_cycles'])<28800)
                self.assertTrue(0<int(r['peak'])<28800)
                self.assertEqual(r['at_or_above_400us'],'0')
                self.assertTrue(0<int(r['config'])<int(r['lcd_start'])<int(r['first_frame']))
                self.assertTrue(0<int(r['route'])<int(r['first_frame']))
        self.assertCountEqual([(int(r['id']),int(r['fill'],16)) for r in rows('sram')],
                              [(i,b) for i in range(37) for b in (85,170,255)])

    def test_mixed(self):
        for r in self.matrix('stress'):
            self.assertEqual(int(r['frames']),16)
            self.assertLess(int(r['warm_peak']),28800)
            self.assertLessEqual(int(r['busy_peak']),36000)
        data=self.matrix('endurance')
        self.assertEqual({r['cause'] for r in data},{'fan','both','drive','swr'})
        extended=rows('extended')
        models={r['id']:r['model'] for r in self.matrix('signals')}
        self.assertCountEqual([models[r['id']] for r in extended],set(models.values()))
        self.assertTrue(all(int(r['cycles'])>=12 for r in extended))
        for r in data+extended:
            self.assertEqual(int(r['commits']),1+int(r['cycles']))
            self.assertGreater(int(r['cpu1_fault']),0)
            self.assertGreater(int(r['telemetry']),0)

    def test_rollback(self):
        for r in self.matrix('storage','profile'):
            size=64*(int(r['pages'])+2)
            self.assertEqual(size,int(r['max_journal_bytes']))
            self.assertEqual(0xc000+size-1,int(r['last_address'],16))
            self.assertLessEqual(size,0x2900)
            self.assertEqual((r['cut_recoveries'],r['snapshot_match']),('2','1'))

    def test_peripherals(self):
        profiles={r['id']:r['build'] for r in self.matrix('signals')}
        self.assertCountEqual([(r['id'],r['build'],r['cpu']) for r in rows('peripherals')],
                              [(i,b,c) for i,b in profiles.items() for c in ('1','2')])

"""Cross-check published original and replacement evidence without firmware."""
import csv
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]/'hardware'/'bounds-study'


def read(name):
    with (ROOT/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))


def indexed(name):
    rows=read(name)
    assert sorted(int(r['id']) for r in rows)==list(range(37))
    return {r['build']:r for r in rows}


class Bounds(unittest.TestCase):
    def test_settings(self):
        data=read('summary')
        self.assertCountEqual([(int(r['id']),int(r['seed'])) for r in data],
                              [(i,s) for i in range(37) for s in (0,13,27)])
        self.assertEqual(sum(int(r['shared'])>0 for r in data),102)
        self.assertEqual(sum(int(r['off_power'])>0 for r in data),57)
        self.assertEqual(sum(int(r['changes']) for r in data),len(read('changes')))
        self.assertEqual(sum(int(r['shared']) for r in data),len(read('shared')))
        self.assertEqual({r['pc'] for r in read('wide')},{'0x1074','0x1078','0x107c','0x1080'})

    def test_operate(self):
        samples=indexed('sample')
        idle,operate,active=map(indexed,['idle','operate','activity'])
        affected=set()
        for name,b in samples.items():
            if not b['loop']:continue
            self.assertEqual(idle[name]['overlap_stores'],'0')
            self.assertEqual(idle[name]['before'],idle[name]['after'])
            size=max(0,-int(b['gap_bytes']))
            for rows in (operate,active):
                r=rows[name]
                self.assertEqual(len(r['after']),2*size)
                self.assertEqual(int(r['overlap_stores'])>0,bool(size))
                if size:
                    self.assertEqual(r['first_phase'],'operate')
                    self.assertNotEqual(r['before'],r['after'])
                    affected.add(name)
        self.assertEqual(len(affected),19)
        self.assertEqual(affected,{r['build'] for r in read('summary') if int(r['off_power'])})

    def test_capture(self):
        rows=read('ic5')
        self.assertEqual(len(rows),74)
        for duty,expected in [('25',3),('75',0)]:
            sample=[r for r in rows if r['duty']==duty]
            self.assertEqual(sum(r['irqs']=='180' for r in sample),31)
            unused=[r for r in sample if r['irqs']=='180' and not r['spi04']]
            self.assertEqual(len(unused),29)
            self.assertTrue(all(int(r['sample_writes'])==expected and
                                r['sample_reads']==r['counter_resets']=='0' for r in unused))

    def test_repeated_recovery(self):
        rows=read('restarts')
        self.assertCountEqual([(int(r['id']),int(r['cycle'])) for r in rows],
                              [(i,n) for i in range(37) for n in range(3)])
        self.assertTrue(all(2<=int(r['prefix_bytes'])<64 and
                            r['exact_outside_journal']=='1' for r in rows))

    def test_panel(self):
        rows=read('panel')
        self.assertEqual(sorted(int(r['id']) for r in rows),list(range(37)))
        for r in rows:
            self.assertEqual((r['restart_oc2'],r['restart_oc3']),('2640','3200'))
            self.assertEqual((r['guard_fault'],r['phase']),('8','5'))
            self.assertGreater(int(r['quiet_samples']),0)
            self.assertEqual((r['prior_phase'],r['cause']),('1','timeout'))
            self.assertTrue(100 <= float(r['first_trip_ms']) < float(r['ms']))
        self.assertEqual(len(read('collisions')),185)
        self.assertLess(max(int(r['peak']) for r in read('collisions')),28800)
        self.assertEqual(sum(int(r['cycles']) for r in read('extended')),90)

    def test_mixed_endurance(self):
        rows=read('soak100')
        self.assertCountEqual([int(r['id']) for r in rows],range(37))
        self.assertEqual({r['cause'] for r in rows},{'fan','drive','swr','both'})
        for r in rows:
            with self.subTest(profile=r['id']):
                self.assertEqual((r['cycles'],r['commits']),('100','101'))
                self.assertGreater(float(r['ms']),200000)
                for field in ('telemetry','flips','min_edges','pulses'):
                    self.assertGreater(int(r[field]),0)
                if r['cause']=='fan':
                    self.assertEqual(r['cpu1_fault'],'64')
                    self.assertIn(r['cpu2_fault'],('4','5'))
                else:
                    self.assertEqual((r['cpu1_fault'],r['cpu2_fault']),('8','0'))

    def test_route_timeout(self):
        rows=read('route')
        self.assertCountEqual([int(r['id']) for r in rows],range(37))
        trips={r['id']:r['first_trip_ms'] for r in read('panel')}
        for r in rows:
            with self.subTest(profile=r['id']):
                self.assertEqual(r['first_trip_ms'],trips[r['id']])
                self.assertGreaterEqual(int(r['cpu_elapsed']),100)
                for field in ('reply','mask3','peer_ok'):
                    self.assertEqual(r[field],r['samples'])
                for field in ('source_present','source_ack','source_quiet','verify_steps'):
                    self.assertEqual(r[field],'0')
                self.assertGreater(float(r['longest_peer_clear_ms']),5)

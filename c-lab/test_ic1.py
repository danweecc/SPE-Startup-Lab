"""Recorded stock activity tests and live replacement telemetry."""
import csv
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from sensor_report import query,decode
from autonomous import Pair

def rows(name):
    with (Path(__file__).resolve().parents[1]/'hardware'/'bounds-study'/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))


class Evidence(unittest.TestCase):
    def test_phase(self):
        profiles=rows('ic1')
        self.assertEqual(len(profiles),37)
        self.assertEqual({(r['IC1CON'],r['T4CON']) for r in profiles},{('0x80e1','0x800a')})
        trials=rows('bursts')
        self.assertCountEqual([(r['build'],int(r['length']),int(r['trial'])) for r in trials],
                              [(r['build'],n,i) for r in profiles for n in (2,10,30,240)
                               for i in range(45 if r['ticks']=='2' else 90)])
        for length,detected in [(2,1797),(10,1973),(30,1980)]:
            group=[r for r in trials if int(r['length'])==length]
            self.assertEqual(sum(bool(r['irq_any']) for r in group),detected)
            self.assertFalse(any(r['khz_any'] for r in group))
        long=[r for r in trials if r['length']=='240']
        self.assertTrue(all(int(r['first_irq'])<int(r['exact_khz']) and r['end_khz']=='7140' for r in long))
        self.assertEqual(sum(r['first_irq']==r['first_count'] for r in long),1950)

    def test_gaps(self):
        group=rows('gaps')
        self.assertEqual(len(group),592)
        for name in {r['build'] for r in group}:
            a,b=([r for r in group if r['build']==name and r['mode']==k] for k in ('normal','no_ic1'))
            self.assertEqual([r['counting'] for r in a],[r['counting'] for r in b])
            self.assertGreater(int(a[0]['exact']),0)
            self.assertTrue(all(r['irq_services']==r['exact']=='0' for r in b))
            self.assertEqual(a[-1]['peak_end'],'12')

    def test_history(self):
        data=rows('health')
        self.assertCountEqual([(int(r['id']),r['case'],int(r['repetition'])) for r in data],
                              [(i,c,j) for i in range(37) for c in ('short','counter','envelope','paired')
                               for j in range(1,2 if c=='paired' else 4)])
        for r in data:
            mask={'counter':1,'envelope':2}.get(r['case'],0)
            self.assertEqual(int(r['flags']),mask if r['repetition']=='3' else 0)
            self.assertEqual(int(r['paired']),int(r['case']=='paired'))

    def test_file_and_reboot(self):
        with TemporaryDirectory() as folder:
            log=Path(folder)/'health.jsonl'
            for bursts in (3,0):
                p=Pair(7,graphics=True,journal=True)
                p.frequency_khz=0
                p.advance(480)
                old=bytes(p.m.ee)
                for _ in range(bursts):
                    p.frequency_khz=7140
                    p.advance(66)
                    p.frequency_khz=0
                    p.advance(56)
                q=query(p,log)
                self.assertEqual(q['counter_only'],bursts)
                self.assertEqual(bytes(p.m.ee),old)
                bad=bytearray(p.m.tx[1][-36:])
                bad[18]^=1
                with self.assertRaises(ValueError):decode(bad)
            self.assertEqual([json.loads(line)['flags'] for line in log.read_text().splitlines()],[1,0])

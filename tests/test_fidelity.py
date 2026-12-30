"""Offline unit and evidence checks for the fidelity audit."""
import csv
import io
import json
import math
import struct
import unittest
from collections import Counter
from types import SimpleNamespace as NS
from zipfile import ZipFile
from board_profiles import FAMILIES, identify
from fidelity_report import ROOT, PHASES, checks, classify, read
from fidelity_static import direct
from flash import stock_catalog
from pa_supply import profiles, current_code, sample10, Settings, Supply


class Coverage(unittest.TestCase):
    def test_early_2k(self):
        folder = ROOT / 'hardware/early-2k'
        layouts = json.loads((ROOT / 'evidence/rf-layouts.json').read_text())
        builds = stock_catalog()[38:45]
        pairs = read(folder / 'web.diff.csv')
        self.assertEqual([r['build'] for r in pairs], [s['name'] for s in builds])
        self.assertEqual(len(set(r['cpu2_sha256'] for r in pairs[1:6])), 1)
        for spec, row in zip(builds, pairs):
            for cpu in (1, 2):
                self.assertEqual(spec['images'][cpu-1]['sha'], row[f'cpu{cpu}_sha256'])
        trials = read(folder / 'sequence.csv')
        self.assertEqual(len({(r['id'], r['order'], r['khz']) for r in trials}), 42)
        for r in trials:
            spec = builds[int(r['id'])-38]
            first = layouts[spec['images'][0]['sha']]['ptt_first']
            matched = first == (r['order'] == 'ptt-first')
            self.assertEqual((r['state'],r['writes']), ('9','3') if matched else ('15','0'))

    def test_auto_recovery_and_edges(self):
        folder = ROOT / 'hardware/auto-45'
        rows = read(folder / 'rollback.csv')
        self.assertEqual({int(r['profile']) for r in rows}, set(range(37)))
        self.assertTrue(all(r['snapshot_match']=='1' and r['cut_recoveries']=='2' for r in rows))
        outcomes = {'29143':'fault', '50100':'saved', '53062':'no-match'}
        rows = read(folder / 'matrix.csv')
        self.assertEqual({(int(r['id']),r['khz']) for r in rows},
                         {(i,f) for i in range(37) for f in outcomes})
        for r in rows:
            self.assertEqual(r['outcome'], outcomes[r['khz']])
            self.assertEqual(int(r['writes']) > 0, r['outcome']=='saved')

    def test_rules(self):
        self.assertEqual(classify(1,0x7040,4,'R'),'fixed-ready')
        self.assertEqual(classify(1,0x7040,4,'W'),'device')
        self.assertEqual(classify(2,0x6011,1,'R'),'readback')
        self.assertEqual(classify(2,0x6010,4,'R'),'simplified')
        self.assertEqual(classify(2,0x86050,4,'R'),'fixture')
        self.assertEqual(classify(1,0x5400,4,'W'),'unknown')
        self.assertEqual(classify(1,0x9001,4,'R'),'unknown')

    def test_direct(self):
        # LUI + LW followed by a clobber. The second LW is unresolved.
        image = struct.pack('<4I',0x3c08bf88,0x8d096050,0x24080000,0x8d096050)
        self.assertEqual(list(direct(image,len(image))),[(4,0x86050,4,'R')])

    def test_profiles(self):
        for row in stock_catalog():
            name = row['name']
            family = FAMILIES[int(name[-1])]
            pair = [image['sha'] for image in row['images']]
            self.assertEqual(identify(*pair,name)[1],family.controller)
            info = profiles()[pair[0]]
            self.assertIn(name,info['files'])
            self.assertEqual(current_code(info,0),512 if info['taurus'] else 0)
            for amps in (0,0.5,10,40,60,100):
                raw = amps*10/info['gain']
                original = 512+round(raw/.8695) if info['taurus'] else round(raw/.8064)
                self.assertEqual(current_code(info,amps),original)
                self.assertEqual(sample10(original),min(original,1023))

    def test_sensor(self):
        for info in profiles().values():
            r=NS(time=0,delta=36000,p=NS(adc=[0]*16))
            b=NS(r=r,vout=40.)
            q=Supply.__new__(Supply)
            q.cfg=Settings(info['volts'],info['codes'],sensor_ms=10)
            q.current=10.
            q.info=info
            q.measured_a=q.measured_v=0.
            q.inject(b)
            self.assertAlmostEqual(q.measured_a,10*(1-math.exp(-.1)))
            old=q.measured_a
            q.inject(b)
            self.assertEqual(old,q.measured_a)
            r.time=10
            b.vout=q.current=0.
            q.inject(b)
            self.assertAlmostEqual(q.measured_a,old/math.e)
            r.time=0
            q.inject(b)
            self.assertEqual(q.measured_a,0)
        with self.assertRaises(ValueError):
            Settings((32,38,48),(),sensor_ms=-1)

    def test_matrix(self):
        folder=ROOT/'hardware/fidelity'
        stock=read(folder/'stock.csv')
        self.assertEqual([r['name'] for r in stock],[r['name'] for r in stock_catalog()])
        self.assertEqual(len(stock),45)
        self.assertTrue(all(r['flagged']=='0' and r['rf1_high_1800']=='1' for r in stock))
        self.assertEqual(Counter(r['phase'] for r in read(folder/'phases.csv')),
                         Counter({phase:45 for phase in PHASES}))
        self.assertEqual(sum(int(r['hits']) for r in stock),
                         sum(int(r['hits']) for r in read(folder/'access.csv')))
        snapshots = read(folder/'phases.csv')
        for row in stock:
            states = {s['phase']:s for s in snapshots if s['id']==row['id']}
            self.assertEqual(list(states),list(PHASES))
            for field,val in checks(states).items():
                self.assertEqual(row[field],str(int(val)))
                if field != 'rf1_high_500':
                    self.assertTrue(val,(row['id'],field))
        auto = read(folder/'replacement.csv')
        self.assertEqual([int(r['id']) for r in auto], list(range(37)))
        self.assertTrue(all(r['auto_reads']==r['auto_writes']=='0' and
                            all(r[k]=='1' for k in ('parity','cat','menu','analog')) for r in auto))
        with ZipFile(folder/'events.zip') as z:
            totals = Counter()
            for r in csv.DictReader(io.TextIOWrapper(z.open('events.csv'),encoding='utf8')):
                label = classify(int(r['cpu']),int(r['offset'],16),int(r['size']),r['op'])
                self.assertEqual(r['treatment'],label)
                self.assertNotIn(label, ('unknown','unsupported'))
                totals[r['id']]+=int(r['hits'])
            self.assertEqual(totals,{r['id']:int(r['hits']) for r in stock})
        for name in ('inputs','events'):
            with ZipFile(folder/(name+'.zip')) as z:
                self.assertIsNone(z.testzip())


if __name__ == '__main__':
    unittest.main()

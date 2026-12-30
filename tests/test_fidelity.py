"""Offline unit and evidence checks for the fidelity audit."""
import csv
import io
import json
import math
import os
from pathlib import Path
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
    def test_supplemental_accesses(self):
        folder = Path(os.environ.get('SPE_AUDIT_RESULTS', ROOT/'hardware/closure-45'))
        keys = 'id cpu offset size op'.split()
        def key(r):
            return tuple(r[k] for k in keys)
        baseline = {key(r): r for r in read(ROOT/'hardware/fidelity/unseen.csv')}
        rows = read(folder/'resolved.csv')
        self.assertEqual(len(rows), 963)
        self.assertEqual({key(r) for r in rows}, set(baseline))
        self.assertEqual(Counter(r['mode'] for r in rows), {'paired':153, 'isolated':810})
        for r in rows:
            src = baseline[key(r)]
            self.assertEqual(r['register'], src['register'])
            self.assertIn(r['pc'], src['sites'].split())
            self.assertGreater(int(r['hits']), 0)
            paired = r['phase'] in ('edges', 'counter', 'cat')
            self.assertEqual(paired, r['mode']=='paired')
        boards = read(folder/'boards.csv')
        self.assertEqual([r['build'] for r in boards], [r['name'] for r in stock_catalog()])
        self.assertEqual(sum(int(r['if1'])>0 and int(r['if2'])>0 for r in boards), 38)
        for r in boards:
            self.assertEqual(r['ic5con2']=='0x0', r['model']=='2K-FA')
            self.assertEqual(r['oc2con2']=='0x0', r['model']=='2K-FA')

    def test_failure_matrix(self):
        folder = Path(os.environ.get('SPE_AUDIT_RESULTS', ROOT/'hardware/closure-45'))
        cases = 'hang1 hang2 reset1 reset2 rail1 rail2 spi both'.split()
        rows = read(folder/'active.csv')
        self.assertEqual(len(rows), 296)
        self.assertEqual({(int(r['id']),r['case']) for r in rows},
                         {(i,c) for i in range(37) for c in cases})
        for r in rows:
            self.assertEqual((r['bias_off'],r['inhibit_mask'],r['ee_equal']), ('1','3','1'))
            self.assertEqual(r['contacts']=='0', r['case']=='both')
        drive = read(folder/'drive.csv')
        self.assertEqual(len(drive), 148)
        self.assertEqual({(int(r['id']),r['fault'],r['responsive']) for r in drive},
                         {(i,c,v) for i in range(37) for c in ('reset1','reset2') for v in '01'})
        for r in drive:
            self.assertEqual((r['ee_equal'],r['held_exposures'],r['fast_exposures']), ('1','0','0'))
            if r['fault'] == 'reset1':
                self.assertEqual((float(r['edge_ms']),float(r['drive_at_edge_W'])), (3,10))
            else:
                self.assertEqual(int(r['edges']), 0)
        rollback = (folder/'recovery.csv' if 'SPE_AUDIT_RESULTS' in os.environ
                    else ROOT/'hardware/auto-45/rollback.csv')
        self.assertEqual([(int(r['profile']), r['cut_recoveries'], r['snapshot_match'])
                          for r in read(rollback)], [(i,'2','1') for i in range(37)])
        for name in ('descriptor','cold','fault','torn'):
            rows = read(folder/(name+'.csv'))
            self.assertEqual([int(r.get('id',r.get('profile'))) for r in rows], list(range(37)))
            for r in rows:
                if name == 'descriptor':
                    self.assertEqual(r['restart_state'], '10')
                    self.assertTrue(int(r['missing_cpu1_fault']) and int(r['missing_cpu2_fault']))
                if name == 'torn':
                    self.assertEqual((r['changed_bytes'],r['recovered']), ('3','2'))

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

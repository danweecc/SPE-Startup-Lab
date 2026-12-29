import csv
import unittest
from collections import Counter
from residual_rail import OUT,discharge,sweep

def rows(name):
    with (OUT/(name+'.csv')).open(newline='') as f:
        return list(csv.DictReader(f))

class Evidence(unittest.TestCase):
    def test_save(self):
        data=rows('stale-save')
        cases={(x['build'],x['case'],x['delta_us']):x for x in data}
        self.assertEqual(len(cases),296)
        affected=set()
        for build in {x['build'] for x in data}:
            early=lambda case:cases[build,case,'-10000']
            late=lambda case:cases[build,case,'160000']
            self.assertEqual(early('auto')['final'],late('auto')['final'])
            self.assertEqual(early('auto')['result'],'exit')
            if early('none')['changed']:
                affected.add(build)
                self.assertEqual(early('none')['final'],'12/90/2')
                self.assertEqual(early('undo')['final'],'12/90/2')
                self.assertEqual(early('plus')['final'],'13/90/2')
                self.assertEqual(late('none')['final'],'4/22/2')
        self.assertEqual(Counter(x[-1] for x in affected),dict(zip('2345',[5,3,4,1])))
        checks=rows('stale-verify')
        self.assertEqual(len(checks),78)
        for x in checks:
            self.assertIn(x['build'],affected)
            if x['case']=='loss':self.assertEqual(x['writes'],'0')
            self.assertEqual(x['reboot'],'2/18/2' if x['case']=='auto' else
                             '12/90/2' if x['case']=='none' and x['delta_us']=='-10000' else '4/22/2')

    def test_filter(self):
        bad=[x for x in rows('filter-disturbance') if x['case']=='wrong_filter']
        self.assertEqual(len(bad),37)
        for x in bad:
            self.assertNotEqual(x['original'],x['initial'])
            self.assertEqual(x['initial'],x['final'])
            self.assertEqual(x['port_reads'],'0')
        events=rows('queue-loss')
        self.assertEqual(len(events),444)
        for a,b in zip(events[::2],events[1::2]):
            self.assertEqual((a['build'],a['case']),(b['build'],b['case']))
            if a['case']=='band':self.assertNotEqual(a['filter'],b['filter'])
        self.assertEqual(Counter(x['seen'] for x in rows('queue-reflect') if x['drop']=='1'),{'0':27,'2':10})

    def test_rail(self):
        self.assertEqual(discharge(36,0,500,20,1),36)
        self.assertEqual(discharge(36,1000,500,20,5),0)
        data=list(sweep())
        self.assertEqual(len(data),38*81)
        self.assertTrue(all(0<=x[-1]<=x[3] for x in data))
        measured=rows('analog-veto')
        self.assertEqual(len(measured),37)
        for x in measured:
            self.assertEqual([x[k] for k in 'held_tx ready_tx held_rx ready_rx'.split()],list('0330'))

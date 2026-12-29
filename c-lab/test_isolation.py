"""Public evidence and synthetic fixtures only. No stock packages required."""
import csv
from pathlib import Path
import unittest
from relay_qualification import assess, sources
from interrupt_budget import CaptureBudget
from radio_alc import Transceiver

def rows(name):
    with (Path(__file__).resolve().parents[1]/'hardware/bounds-study'/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))

class Isolation(unittest.TestCase):
    def test_routes(self):
        self.assertEqual(sources('filter',1,0),{'pa'})
        self.assertEqual(sources('L',0,0),{'bypass'})
        self.assertEqual(sources('L',0,0,False),set())
        self.assertEqual(sources('ant',0,0,False),{'bypass'})
        self.assertFalse(sources('ant',0,1))
        self.assertEqual(assess('C',0,1,moving=('KIN','KOUT'))[0],{'bypass','pa'})
        self.assertEqual(assess('selector',1,1)[0],{'radio1','radio2','aux'})
        self.assertEqual(assess('filter',0,0)[1],'contact position unconfirmed')
        self.assertEqual(len(rows('group-paths')),336*3)
        self.assertEqual(len(rows('radio-paths')),318*4)

    def test_original(self):
        data=rows('stock-pickup')
        self.assertEqual(len(data),444)
        self.assertEqual(len({x['build'] for x in data}),37)
        for x,y in zip(data[::6],data[1::6]):
            for k in ('build','target','route_us','kin','kout','bias_off'):
                self.assertEqual(x[k],y[k])
        self.assertTrue(all(x['route_us']=='-1' for x in data if x['case'] not in ('control','an4_low')))
        controls=rows('pickup-rf1')
        self.assertEqual(len(controls),111)
        for x,y,z in zip(controls[::3],controls[1::3],controls[2::3]):
            self.assertEqual(len({v['transitions_us'] for v in (x,y,z)}),1)
        cutoff=rows('pickup-cutoff')
        self.assertEqual(len(cutoff),511)
        for t,n in [(100,73),(1000,73),(5000,73),(10000,73),(20000,51),(50000,32)]:
            events=[x for x in cutoff if int(x['lead_us'])==t and int(x['route_us'])>=0]
            self.assertEqual(len(events),n)
            self.assertTrue(all(x['route_us']==x['nominal_us'] for x in events))

    def test_merge(self):
        # First service starts at cycle 10, flag clears at 38, return at 51.
        b=CaptureBudget(list(range(0,116,4)),flash_wait=0)
        b.edges=5
        b.allocate(25)
        self.assertEqual((b.entries,b.repend,b.capacity),(2,1,0))
        b.allocate(50)
        self.assertEqual((b.irq,b.cycles),(82,150))
        b.edges=1
        b.allocate(150)
        self.assertEqual((b.entries,b.cold),(3,2))
        d=rows('irq-merge')
        self.assertEqual(len(d),222)
        for x in d:
            self.assertLessEqual(int(x['repend']),int(x['entries']))
            self.assertLessEqual(int(x['entries']),int(x['edges']))
            self.assertLessEqual(int(x['charged']),int(x['cycles']))

    def test_radio(self):
        for delay in (3,15):
            r=Transceiver(alc_ms=delay,acknowledge=True)
            values=[r.step(.5,50,False,rg=2,p0=0) for _ in range(120)]
            self.assertGreater(max(values),50)
            self.assertLess(values[-1],11)
            self.assertEqual(values[20]>40,delay==15)
            for _ in range(4):r.step(.5,8,True)
            self.assertFalse(r.ack)
            self.assertGreater(r.step(.5,8,True),0)
            self.assertTrue(r.ack)
        d=rows('dynamic-radio')
        self.assertEqual(len(d),185)
        for x in d:
            self.assertEqual(int(x['overlap']),0)
            self.assertEqual(int(x['commands'])>0,x['mode']=='tracked')
            self.assertEqual(x['end'],'HOLD' if x['mode']=='tracked' else 'FAULT')
        with self.assertRaises(ValueError):Transceiver(alc_ms=-1)

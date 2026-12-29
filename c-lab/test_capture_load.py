"""No original firmware required."""
import csv
from pathlib import Path
import unittest
from ic1_model import EdgeCapture
from edge_compare import sweep


def rows(name):
    with (Path(__file__).resolve().parents[1]/'hardware'/'bounds-study'/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))


class Capture(unittest.TestCase):
    def test_overrun_and_flag(self):
        for show in (False,True):
            c=EdgeCapture(show)
            c.batch(5,lambda i:0xfffffffe+i)
            self.assertEqual(c.fifo,[0xfffffffe,0xffffffff,0,1])
            self.assertEqual((c.pending,c.overflow,c.dropped,c.merged),(True,show,1,4))
            c.clear_flag()
            self.assertFalse(c.pending)
            c.edge(20)
            self.assertTrue(c.pending)
            self.assertEqual(c.dropped,2)
            self.assertEqual([c.read() for _ in range(5)],[0xfffffffe,0xffffffff,0,1,None])
            self.assertFalse(c.overflow)
            self.assertTrue(c.pending)
            c.disable()
            c.clear_flag()
            c.edge(21)
            self.assertFalse(c.pending)

    def test_priority(self):
        data=rows('ic1-execution')
        self.assertEqual(len(data),296)
        self.assertEqual(len({r['build'] for r in data}),37)
        for r in data:
            self.assertEqual(tuple(int(r[k]) for k in ('ic1_ipl','core_ipl','spi_ipl','uart_ipl','instructions','clear_at')),
                             (1,7,2,2,29,18))
            self.assertEqual(int(r['fifo_dropped']),int(r['edges'])-4)
            self.assertEqual(int(r['services']),{50:352,100:192,500:64}[int(r['slice_us'])])

    def test_budget(self):
        records=rows('ic1-budget')
        self.assertEqual(len(records),1332)
        for r in records:
            self.assertGreaterEqual(float(r['unallocated_pct']),0)
            if r['strategy']=='first':
                self.assertEqual(int(r['entries']),16//int(r['gate_ms']))
            elif int(r['khz'])>=28500:
                self.assertGreater(int(r['repending']),0)

    def test_latency(self):
        for gate in (4000,8000):
            first,poll,end=[sweep(gate,24000,m) for m in ('first','poll','completed')]
            self.assertLess(first[5],poll[5])
            self.assertLess(poll[5],end[5])
            self.assertLess(sweep(gate,200,'first')[4],first[4])

    def test_autos(self):
        data=rows('ic1-panel')
        self.assertCountEqual([int(r['id']) for r in data],range(37))
        self.assertTrue(all(int(r['gates'])>0 for r in data))

class FirstEdge(unittest.TestCase):
    def test_foreground(self):
        data=rows('ic1-foreground')
        self.assertEqual(len(data),444)
        names={r['build'] for r in data}
        self.assertEqual(len(names),37)
        for name in names:
            group=[r for r in data if r['build']==name]
            self.assertEqual(len(group),12)
            self.assertEqual(len({r['first_tx_us'] for r in group}),1)
            self.assertEqual(len({r['divergence_us'] for r in group if int(r['display'])}),1)
            for r in group:
                self.assertEqual(int(r['ram_khz']),int(r['khz'])*8//int(r['divider']))
                self.assertEqual(int(r['tx_bytes']),371)
                self.assertEqual(bool(int(r['divergence_us'])),bool(int(r['display'])))

    def test_mixed_and_deadline(self):
        for file in ('edge-mixed','edge-deadline'):
            group=rows(file)
            self.assertCountEqual([int(r['id']) for r in group],range(37))
            for r in group:
                if file=='edge-mixed':
                    self.assertGreater(int(r['ic1']),0)
                    self.assertGreater(int(r['cat_irq']),0)
                    self.assertLessEqual(max(int(r['peak1']),int(r['peak2'])),36000)
                    self.assertEqual((r['pages'],r['frame_bytes']),('5','69'))
                else:
                    self.assertEqual((r['initial_phase'],r['final_phase'],r['fault']),('1','5','8'))

    def test_sensor_isolation(self):
        group=rows('edge-bursts')
        cases='silence carrier short intermittent drop_an4 drop_count block_ic1'.split()
        self.assertCountEqual([(int(r['id']),r['case']) for r in group],
                              [(i,c) for i in range(37) for c in cases])
        for r in group:
            blocked=r['case']=='block_ic1'
            self.assertEqual(int(r['flags']),4 if blocked else 0)
            self.assertEqual(int(r['ic1']),0 if blocked else int(r['active_gates']))
            self.assertEqual(bool(int(r['active_gates'])),r['case'] not in ('silence','drop_count'))

    def test_live_one_shot(self):
        from autonomous import Pair
        from lab import IO
        r=Pair(7,graphics=True,journal=True)
        r.frequency_khz=7140
        r.advance(480)
        m=r.m
        previous=m.irqs[5]
        seen=0
        for _ in range(48):
            r.advance(1)
            if m.lines[3]&1:
                seen=0
            if m.irqs[5]!=previous:
                self.assertEqual(m.irqs[5]-previous,1)
                self.assertFalse(seen)
                seen=1
                previous=m.irqs[5]
            if seen:
                self.assertFalse(m.c.get(IO+0x81060)&32)
                self.assertFalse(m.c.get(IO+0x2000)&0x8000)
        self.assertGreater(previous,50)
        self.assertEqual(r.get(102),7140)

class NoAcknowledgement(unittest.TestCase):
    def test_budget(self):
        from interrupt_budget import InterruptBudget
        a=InterruptBudget(45)
        a.service(0,94)
        self.assertEqual(a.allocate(40),0)
        self.assertEqual(a.debt,20)
        self.assertEqual(a.allocate(18010),2500)
        a.edges=10000
        a.service(5,39)
        self.assertEqual(a.allocate(18000),0)
        self.assertEqual(a.debt,0)
        self.assertEqual(a.allocate(18000),2500)
        self.assertEqual(a.cycles-a.irq,72000)

    def test_clock_sweep(self):
        data=rows('irq-clock')
        self.assertEqual(len(data),37*14)
        self.assertEqual({r['brg'] for r in data},{'233'})
        for r in data:
            self.assertLessEqual(int(r['irq_cycles']),int(r['cycles']))
            if r['khz']=='7140' and r['divide']=='4':
                self.assertNotEqual(int(r['ram_khz']),7140)
            if r['mhz']=='72' and r['divide']=='8' and r['edge_cost']=='0':
                self.assertEqual(r['ram_khz'],r['khz'])
                self.assertEqual(int(r['bytes']),371)

    def test_no_ack(self):
        group=rows('pickup')
        from collections import Counter
        cases='vanished cw ssb digital residual return stuck_an4 stuck_counter common_loss ptt1 overlap cat preselect'.split()
        self.assertEqual(Counter((int(r['id']),r['case']) for r in group),
                         Counter((i,c) for i in range(37) for c in cases))
        for r in group:
            self.assertEqual((r['contacts'],r['grant'],r['unsafe']),('0','0','0'))
            case=r['case']
            self.assertEqual(bool(int(r['writes'])),case=='preselect')
            if case in ('vanished','common_loss'):
                self.assertGreater(float(r['cancel_ms']),float(r['request_ms']))
                self.assertEqual(r['fault'],'0')
            elif case in ('stuck_counter','preselect'):
                self.assertEqual(r['fault'],'0')
            else:
                self.assertEqual((r['fault'],r['final_phase']),('8','5'))
                self.assertAlmostEqual(float(r['fault_ms'])-float(r['request_ms']),100,delta=1)
        self.assertTrue(all(r['writes']=='8' for r in rows('no-ack') if r['case']=='stuck_an4'))

    def test_ended_burst(self):
        d=rows('edge-cancel')
        self.assertCountEqual([int(r['id']) for r in d],range(37))
        self.assertTrue(all(r['final_phase']=='0' and r['fault']=='0' for r in d))

    def test_repeated_requests(self):
        group=rows('repeated-deadline')
        self.assertCountEqual([int(r['id']) for r in group],range(37))
        for r in group:
            self.assertEqual(r['source_ack'],'0')
            self.assertEqual(r['verify_steps'],'0')
            if float(r['first_trip_ms'])>=0:
                self.assertEqual(r['cpu_elapsed'],'100')
            else:
                self.assertGreater(int(r['cancellations']),0)

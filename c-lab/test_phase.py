"""Short, deliberately exaggerated drift tests to cross an entire slot quickly."""
import unittest
from autonomous import Pair
from oscillator import Clock,PLL


class Phase(unittest.TestCase):
    def test_inverse(self):
        for ppm in (30,-30,0):
            for divider in (1,2,4,8):
                for peripheral in (True,False):
                    c=Clock(PLL(ppm=ppm,phase=.72,start_us=0,lock_us=0))
                    c.pb_div=divider
                    c.advance(137)
                    n=c.until(594,peripheral=peripheral)
                    first=c.advance(n-1)[peripheral]
                    self.assertLess(first,594)
                    self.assertGreaterEqual(first+c.advance(1)[peripheral],594)

    def test_slip(self):
        for s in (-2000,2000):
            r=Pair(7,events=True,clocks=(PLL(ppm=s),PLL(ppm=-s)))
            r.advance(350)
            self.assertGreater(abs(r.m.now-r.p.now),18000)
            self.assertTrue(r.wire.stats['frames']>300)
            self.assertEqual(r.wire.stats['frames'],r.m.irqs[31])
            for name in ('idle_slave','tx_full1','tx_full2','overflow1','overflow2'):
                self.assertEqual(r.wire.stats[name],0,(s,name))
            self.assertFalse(r.m.report()['fault'] or r.p.report()['fault'])

    def test_interrupted_word(self):
        r=Pair(7,events=True,clocks=(PLL(),PLL()))
        r.advance(350)
        self.assertTrue(r.wire.remaining)
        before=r.wire.stats['frames']
        r.rail(2,0)
        self.assertFalse(r.wire.remaining)
        self.assertEqual(r.wire.stats['clock_loss'],1)
        r.advance(40)
        self.assertEqual(before,r.wire.stats['frames'])
        self.assertEqual(r.pad(2,1,15),'Z')
        r.rail(2,2600)
        r.advance(10)
        self.assertEqual(r.clocks[1].state,'reset')
        r.rail(2,3300)
        r.advance(20)
        self.assertEqual(r.clocks[1].locks,2)
        self.assertFalse(r.contacts())

    def test_plant_time(self):
        r=Pair(7,events=True,clocks=(PLL(ppm=30),PLL(ppm=-30)))
        r.advance(40)
        dt=[]
        r.advance(100,stimulus=lambda pair,us:dt.append(pair.delta))
        self.assertEqual(sum(dt),18000*100)
        self.assertEqual(len(dt),100)

    def test_step_size(self):
        outcomes=[]
        for quantum in (500,50):
            r=Pair(7,events=True,clocks=(PLL(ppm=30),PLL(ppm=-30)))
            r.advance(80,quantum_us=quantum)
            outcomes.append((r.m.now,r.p.now,r.wire.stats.copy(),r.wire.remaining,r.m.irqs[31]))
        self.assertEqual(*outcomes)

"""Counter quantization during a bounded emulated ATU pulse."""
from unittest import TestCase
from autonomous import Pair
from oscillator import PLL
from probe_panel import PanelProbe


class ProbeCounter(TestCase):
    def run_probe(self,change):
        r=Pair(0,graphics=True,journal=True,events=True,
               clocks=(PLL(ppm=-30),PLL(ppm=30,start_us=2500)))
        probe=PanelProbe(0,dynamic=True)
        probe.assign(1,82.8145+27.4115j)
        r.frequency_khz=14050
        r.advance(420,stimulus=probe)
        saved=bytes(r.m.ee)
        r.key(163)
        r.key(9)
        for _ in range(1500):
            r.advance(1,stimulus=probe)
            if probe.pulses==1 and change:
                r.frequency_khz=change
            self.assertFalse(r.contacts())
            self.assertTrue(r.m.lines[5]&2)
        self.assertGreater(probe.pulses,0)
        if change:
            self.assertTrue(bytes(r.m.ee)==saved)
            self.assertFalse(r.get(132))
            self.assertFalse(r.get(109))
        else:
            self.assertFalse(r.m.report()['fault'])
            self.assertEqual(r.get(132),1)
        return r

    def test_one_count_jitter(self):
        self.run_probe(0)

    def test_larger_step_cancels(self):
        self.run_probe(14054)

    def test_band_change_cancels(self):
        self.run_probe(7100)

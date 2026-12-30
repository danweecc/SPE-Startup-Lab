"""Replay the adaptive seed 1 failure and show ADC input to the protection logic."""
import csv
import sys
from collections import deque
from unittest.mock import patch

from antenna_detector import ratio
from efhw_variants import Source, SWEEP, Sweep
from sweep_pair import Probe, replacement


class Capture(Probe):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.tail=deque(maxlen=8)

    def __call__(self,r,us):
        super().__call__(r,us)
        raw=r.m.adc[:4]
        # Match profile 7 probe_cal.h. Only meaningful on active pulses.
        a,b,c,d=[round(v*112/ref) for v,ref in zip(raw,(52,85,52,52))]
        self.tail.append([us/1000,self.pulses,int(self.on),self.watts if self.on else 0,
                          *self.relays.network,*raw,a,b,c,d,ratio("standard",2,0,c,d,a)])
        if self.pulses==15 and self.on:
            self.source.samples=list(self.tail)


if __name__=='__main__':
    source=Source(True)
    with patch("sweep_pair.Probe",Capture):
        result=replacement(7,50100,Sweep(SWEEP).impedance(50100),graphics=True,
                           stock_bridge="cpu1",response_seed=1,source=source)
    assert result[:3]==(1032,'fault',1409.5) and result[6]==0,result
    with open(sys.argv[1],'w',newline='') as out:
        w=csv.writer(out,lineterminator="\n")
        w.writerow("ms pulse active watts L C side AN0 AN1 AN2 AN3 scaled0 scaled1 scaled2 scaled3 antenna100".split())
        w.writerows(source.samples)

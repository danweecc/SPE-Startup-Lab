"""Probe virtual sensors only. No writes to transmitter permission or hardware."""
from concurrent.futures import ProcessPoolExecutor
import csv
import sys
from autonomous import Pair
from oscillator import PLL
from quiet_observer import QuietObserver


def check(i):
    r=Pair(i,graphics=True,journal=True,events=True,clocks=(PLL(ppm=-30),PLL(ppm=30)))
    r.frequency_khz=0
    r.advance(420)
    observer=QuietObserver()

    def window(n):
        states=[]
        for _ in range(n):
            r.advance(1)
            states.append(observer.sample(r))
            assert not r.contacts() and r.m.lines[5]&2
        return states

    baseline=window(60).count('quiet evidence')
    assert baseline
    for k in range(5):
        r.m.adc[k]=1
        assert window(1)==['activity']
        r.m.adc[k]=0
    r.frequency_khz=14050
    moving=window(64)
    r.frequency_khz=0
    assert 'activity' in moving and 'quiet evidence' not in moving,(i,moving)
    assert 'quiet evidence' in window(60)
    r.m.adc_stalled=True
    stale=window(40)
    fault=r.m.report()['fault']
    assert 'quiet evidence' not in stale and fault&32,(i,stale,fault)
    return [i,baseline,5,moving.count('activity'),moving.count('unknown'),
            stale.count('quiet evidence'),fault]


if __name__=='__main__':
    with ProcessPoolExecutor(4) as pool,open(sys.argv[1],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id baseline_quiet one_count_channels moving_activity moving_unknown stalled_quiet fault'.split())
        for row in pool.map(check,range(37)):
            w.writerow(row)
            f.flush()

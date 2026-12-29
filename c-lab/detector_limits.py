"""Synthetic detector limits and blind spots. No actuator permissions."""
import csv
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from analog_rf import AnalogRF
from autonomous import Pair
from oscillator import PLL
from quiet_observer import QuietObserver

OUT=Path(__file__).resolve().parents[1]/'hardware/bounds-study'


def trial(i):
    rig=Pair(i,graphics=True,journal=True,events=True,clocks=(PLL(ppm=-30),PLL(ppm=30)))
    rig.frequency_khz=0
    rig.advance(420)
    rows=[]
    for case in ('input_only','input_only_stuck','healthy','input_stuck','pa_open','ant_gain','all_blind','blind_counter','reported'):
        detector=AnalogRF()
        if case in ('input_only_stuck','input_stuck','all_blind','blind_counter','reported'):
            detector.channel(4,stuck=0)
        if case in ('pa_open','all_blind','blind_counter','reported'):
            for pin in (0,1,8):
                detector.channel(pin,disconnected=True)
        if case in ('ant_gain','all_blind','blind_counter','reported'):
            for pin in (2,3):
                detector.channel(pin,gain=0.001)
        rig.frequency_khz=14050 if case=='blind_counter' else 0
        obs=QuietObserver()
        states=[]
        for _ in range(60):
            values=detector.step(0 if case.startswith('input_only') else .1,.2,.3,.01,.5)
            rig.m.adc[:5]=values[:5]
            rig.m.adc[8]=values[5]
            rig.advance(1)
            states.append(obs.sample(rig,adc_ok=case!='reported'))
            assert not rig.contacts() and rig.m.lines[5]&2
        quiet=states.count('quiet evidence')
        assert bool(quiet)==(case in ('all_blind','input_only_stuck')),(i,case,states)
        rows.append([i,case,*values,states.count('activity'),states.count('unknown'),quiet])
    return rows


def sweep():
    for case,cfg in [('nominal',{}),('half_gain',dict(gain=.5)),('offset',dict(offset=1)),
                     ('negative',dict(offset=-1)),('noise',dict(noise=1))]:
        for uw in [0,1,10,30,50,60,100,250,500,1000,2000,5000,10000,20000,50000,100000,1000000]:
            d=AnalogRF()
            for pin in (0,4):
                d.channel(pin,seed=20+pin,**cfg)
            a=[d.step(uw/1e6,0,0,uw/1e6,.5) for _ in range(220)][20:]
            yield [case,uw,*[sum(v[k]>0 for v in a) for k in (0,4)],
                   *[max(v[k] for v in a) for k in (0,4)]]

if __name__=='__main__':
    with (OUT/'floor.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('case uW PA_positive input_positive PA_max input_max'.split())
        w.writerows(sweep())
    with ProcessPoolExecutor(6) as pool,(OUT/'blind.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id case AN0 AN1 AN2 AN3 AN4 AN8 activity unknown quiet'.split())
        for rows in pool.map(trial,range(37)):
            w.writerows(rows)
            f.flush()

"""Sensitivity calculation only. No component values inferred from stock code."""
import math
import csv
from pathlib import Path

OUT=Path(__file__).resolve().parents[1]/'hardware'/'bounds-study'

def discharge(v,ms,tau_ms,mf,amps):
    if min(v,ms,amps)<0 or min(tau_ms,mf)<=0:raise ValueError("invalid circuit parameter")
    drop=amps*tau_ms/mf
    return max(0.,v+(v+drop)*math.expm1(-ms/tau_ms))

def sweep():
    with (OUT/'switch-period.csv').open() as f:
        for x in csv.DictReader(f):
            if x['mode']!='held' or not x['RF0']:continue
            start,end=map(int,x['RF0'].split())
            release=int(x['RF1'].split()[-1])
            for event,t in [('filter',int(x['filter'].split()[0])),('C',int(x['C'].split()[-1]) if x['C'] else None),('enable',end)]:
                if t is None:continue
                for v in (36,44.1,50.3):
                    for tau in (300,500,800):
                        for mf in (5,20,50):
                            for amps in (0,1,5):
                                idle=max(0,min(t,release)-start)/1000
                                remaining=(t-start)/1000-idle
                                volts=discharge(discharge(v,idle,tau,mf,0),remaining,tau,mf,amps)
                                yield [x['build'],event,(t-start)/1000,v,tau,mf,amps,round(volts,3)]

if __name__=='__main__':
    with (OUT/'residual-rail.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('build event elapsed_ms initial_V tau_ms mF load_A residual_V'.split())
        w.writerows(sweep())

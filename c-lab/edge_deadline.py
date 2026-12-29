"""Measure the one-shot ISR alone, and check the unrelated switching deadline."""
from concurrent.futures import ProcessPoolExecutor
import csv
from capture_load import OUT
from autonomous import Pair
from cycle_model import Cycles
from sensor_report import query

def trial(i):
    r=Pair(i,graphics=True,journal=True)
    r.frequency_khz=0
    r.advance(480)
    c=r.m
    probe=Cycles(c)
    costs=[]
    orig=c.execute
    def execute(n):
        if c.dispatch.stack!=[5]:return orig(n)
        a=probe.sample()
        orig(n)
        b=probe.sample()
        costs.append((b[0]-a[0],b[2]-a[2]+probe.cfg.irq_entry))
    c.execute=execute
    for active in (False,True):
        r.advance(48)
        if active:
            r.frequency_khz=50500
            c.adc[4]=46
        r.advance(144,quantum_us=100)
        r.frequency_khz=c.adc[4]=0
        r.advance(24,quantum_us=100)
        query(r)
    assert costs
    start=r.get(130)
    for t in range(1,201):
        r.advance(1)
        if c.report()['fault']:break
    assert c.lines[5]&2 and not r.contacts()
    return [i,len(costs),max(a for a,b in costs),max(b for a,b in costs),start,r.get(130),c.report()['fault'],t*500 if c.report()['fault'] else 0]

if __name__=='__main__':
    with ProcessPoolExecutor(6) as pool,(OUT/'edge-cancel.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id entries instructions peak_cycles initial_phase final_phase fault after_query_us'.split())
        for row in pool.map(trial,range(37)):
            w.writerow(row)
            f.flush()

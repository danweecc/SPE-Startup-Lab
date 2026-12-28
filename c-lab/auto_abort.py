"""Interrupt the first pulse. Require withdrawal and no EEPROM programming."""
import csv,sys
from concurrent.futures import ProcessPoolExecutor
from auto_probe import Pair,Probe,catalog


def run(job):
    i,case=job
    r=Pair(i,journal=True)
    q=Probe(i,65+15j)
    r.advance(400,stimulus=q)
    r.key(9)
    r.advance(40,stimulus=q)
    assert q.on
    if case=='drive': r.m.adc[4]=100
    if case=='ptt': r.p.port[3]=0
    if case=='loss': q.watts=0
    if case=='cancel': r.key(9)
    if case=='comparator': r.m.port[0]&=~0x4000
    if case=='over': q.watts=8
    if case=='retune': r.frequency_khz=7190
    for t in range(80):
        r.advance(1,stimulus=q)
        if not q.on:
            break
    assert not q.on and not r.get(109),(i,case,t,r.m.report())
    r.advance(120,stimulus=q)
    fault=r.m.report()['fault']
    assert not q.overlap and not r.m.changes and bytes(r.m.ee)==r.base
    assert not r.contacts() and not r.get(132) and r.m.lines[5]&2
    if case in ('comparator','over','loss'):
        assert fault&8,(i,case,fault)
    return [i,catalog()[i]['name'],case,(t+1)/2,fault,len(r.m.changes)]


if __name__=='__main__':
    with ProcessPoolExecutor(7) as pool,open(sys.argv[1],"w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("profile build case off_ms fault changes".split())
        for row in pool.map(run,[(i,c) for i in range(37) for c in
                                 ('drive','ptt','loss','over','comparator','retune','cancel')]):
            w.writerow(row)
            f.flush()

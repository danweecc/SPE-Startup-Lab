"""Interrupt the first pulse. Require withdrawal and no EEPROM programming."""
import csv,sys
from concurrent.futures import ProcessPoolExecutor
from auto_probe import Pair,Probe,catalog


def run(job, *, raw=False):
    i,case=job
    r=Pair(i,journal=True,raw_bridge=raw)
    q=Probe(i,65+15j)
    if raw:
        from relay_bank import Contacts
        q.stock_bridge=True
        q.relays=Contacts()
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
    if case=='under': q.watts=3
    if case=='retune': r.frequency_khz=7190
    for t in range(80):
        r.advance(1,stimulus=q)
        if not q.on:
            break
    assert not q.on and not r.get(109),(i,case,t,r.m.report())
    # A bridge trip can self-clear after 50 ms of quiet. Sample at
    # withdrawal as well as after the quiet interval.
    at_release=r.m.report()['fault']
    r.advance(120,stimulus=q)
    fault=r.m.report()['fault']
    assert not q.overlap and not r.m.changes and bytes(r.m.ee)==r.base
    assert not r.contacts() and not r.get(132) and r.m.lines[5]&2
    if case in ('comparator','over','under','loss'):
        observed=at_release if raw else fault
        assert observed&8,(i,case,at_release,fault)
    return [i,catalog()[i]['name'],case,(t+1)/2,fault,len(r.m.changes)]+([at_release] if raw else [])


def raw_case(job):
    return run(job,raw=True)


if __name__=='__main__':
    with open(sys.argv[1],"w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        raw='--raw' in sys.argv
        w.writerow("profile build case off_ms fault changes".split()+(["at_release"] if raw else []))
        cases=('drive','ptt','loss','over','comparator','retune','cancel')
        if raw: cases+=('under',)
        with ProcessPoolExecutor(4) as workers:
            for row in workers.map(raw_case if raw else run,[(i,c) for i in range(37) for c in cases]):
                w.writerow(row)
                f.flush()

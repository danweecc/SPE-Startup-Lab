"""Offline negative controls and reproducible reset phase sampling."""
import csv, random, sys
from concurrent.futures import ProcessPoolExecutor
from auto_probe import Pair, Probe
from power_cuts import outside, interrupted


def trial(task):
    i,case=task
    rng=random.Random(37000+i*31+CASES.index(case))
    r=Pair(i,cold=True,journal=True)
    q=Probe(i,82.8145+27.4115j)
    r.frequency_khz=14050
    def run(n):
        r.advance(n,stimulus=q)
    run(350)
    side=rng.randint(1,2)
    delay=0
    if isinstance(case,int):
        r.key(9)
        run(14)
        assert q.on
        if not case:
            step=r.divider.step
            r.divider.step=lambda rig,khz:step(rig,0)
        else:
            r.frequency_khz=case
        for k in range(120):
            run(1)
            if not r.get(109) and not q.on: break
        assert not r.get(109) and not q.on and not r.m.changes
        run(120)
        assert bytes(r.m.ee)==r.base and not r.m.changes
        return [i,case,0,0,(k+1)/2,r.contacts(),r.m.report()['fault'],r.p.report()['fault']]
    if case in ('write','tune'):
        r.key(9)
        if case=='write':
            for k in range(4500):
                run(1)
                if r.m.storage.pending and r.m.storage.pending[1]>=65536: break
            _,a,data=r.m.storage.pending
            delay=rng.randint(1,63)
            torn=interrupted(bytes(r.m.ee),a,data,delay)
            x=Pair(i,cold=True,journal=True,restart=torn)
            x.advance(480,stimulus=Probe(i,q.load))
            assert outside(x.m.ee)==outside(r.base) and x.get(139)==2
            return [i,case,0,delay,'',x.contacts(),x.m.report()['fault'],x.p.report()['fault']]
        delay=rng.randint(14,290)
    elif case=='shutdown':
        r.key(10)
        delay=rng.randint(18,400)
    else:
        r.key(13)
        delay=rng.randint(14,155)
        if case!='ramp':
            run(430)
            r.p.port[5]=0
            delay=rng.randint(13,17) if case=='switch' else rng.randint(150,250)
    run(delay)
    before=r.contacts()
    r.reset_cpu(side,independent=True)
    if side==1: r.m.lines.setdefault(0,0)
    last=0
    for k in range(240):
        run(1)
        if q.on or not (r.m.lines[5]&2 and r.p.lines[1]&49152==49152):
            last=k+1
    assert last<240 and not r.m.changes and bytes(r.m.ee)==r.base,(i,case,side,last,q.on,r.m.lines,r.p.lines,r.m.report(),r.p.report(),delay)
    return [i,case,side,delay,last/2,r.contacts(),r.m.report()['fault'],r.p.report()['fault'],before]


CASES=[7100,0,14051,'ramp','switch','tx','tune','write','shutdown']
if __name__=='__main__':
    with ProcessPoolExecutor(6) as pool, open(sys.argv[1],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id case cpu offset_half_ms_or_torn_bytes cancel_ms_or_last_unsafe_ms contacts fault1 fault2 initial_contacts'.split())
        for row in pool.map(trial,[(i,c) for i in range(37) for c in CASES]):
            w.writerow(row+['']*(9-len(row)))
            f.flush()

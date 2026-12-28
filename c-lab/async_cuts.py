"""Interrupt a paced settings write after two bytes, then boot from the torn image."""
import csv,sys
from concurrent.futures import ProcessPoolExecutor
from cycle_model import workload
from autonomous import Pair
from power_cuts import outside,interrupted


def trial(i):
    r=workload(i,96)
    before=outside(bytes(r.m.ee))
    for n in range(320):
        r.advance(1)
        pending=r.m.storage.pending
        if pending and pending[1]==0:
            torn=interrupted(bytes(r.m.ee),0,pending[2],2)
            break
    else:raise AssertionError(i)
    assert outside(torn)!=before
    b=Pair(i,graphics=True,journal=True,restart=torn)
    b.m.storage.ticks_per_bit=96
    for t in range(600):
        b.advance(1)
        assert not b.contacts() and b.m.lines[5]&2
        if b.get(139)==2 and b.get(38):break
    assert b.get(38) and not b.m.report()['fault'] and not b.p.report()['fault'],(i,b.m.report(),b.p.report())
    assert outside(bytes(b.m.ee))==before
    return [i,(n+1)/2,(t+1)/2,b.m.storage.waits,1]


if __name__=='__main__':
    with ProcessPoolExecutor(5) as pool,open(sys.argv[1],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id cut_ms configured_ms busy_returns restored_outside_journal'.split())
        for row in pool.map(trial,range(37)):
            w.writerow(row)
            f.flush()

"""Restart from three independently torn virtual settings writes per profile."""
import csv,sys,random
from concurrent.futures import ProcessPoolExecutor
from autonomous import Pair
from power_cuts import outside, interrupted


def run(i):
    rng=random.Random(4410+i)
    image=None
    rows=[]
    for cycle in range(3):
        r=Pair(i,graphics=True,cold=True,journal=True,restart=image)
        r.m.storage.ticks_per_bit=96
        r.advance(410)
        before=outside(bytes(r.m.ee))
        for k in (17,17,16,17):
            r.key(k)
            r.advance(36)
        r.key(17)
        for _ in range(300):
            pending=r.m.storage.pending
            if pending and pending[1]==0:break
            r.advance(1)
        else:raise AssertionError((i,cycle,'target not reached'))
        n=rng.randint(2,63)
        damaged=interrupted(bytes(r.m.ee),0,pending[2],n)
        assert outside(damaged)!=before
        b=Pair(i,graphics=True,cold=True,journal=True,restart=damaged)
        b.m.storage.ticks_per_bit=96
        for t in range(600):
            b.advance(1)
            assert not b.contacts() and b.m.lines[5]&2
            if b.get(139)==2 and b.get(38):break
        assert b.get(38) and not b.m.report()['fault'] and not b.p.report()['fault']
        image=bytes(b.m.ee)
        assert outside(image)==before
        rows.append([i,cycle,n,(t+1)/2,1])
    return rows


if __name__=='__main__':
    with ProcessPoolExecutor(7) as pool,open(sys.argv[1],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id cycle prefix_bytes recovered_ms exact_outside_journal'.split())
        for data in pool.map(run,range(37)):
            w.writerows(data)
            f.flush()

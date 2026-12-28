"""Observe live TMR4 differences. Never feed a quiet decision back to CPU1."""
import csv,sys,random
from concurrent.futures import ProcessPoolExecutor
from autonomous import Pair
from oscillator import PLL

TMR4=0x1f800c10


def run(i):
    rng=random.Random(3187+i)
    r=Pair(i,cold=True,graphics=True,journal=True,events=True,seeds=(1,2),
           clocks=(PLL(ppm=-30),PLL(ppm=30)))
    r.m.storage.ticks_per_bit=96
    r.advance(360)
    r.key(0xa3)
    r.advance(80)
    saved=bytes(r.m.ee)
    prev=None
    zeros=0
    rows=[]
    def sample():
        nonlocal prev,zeros
        r.advance(1)
        c=r.m
        opened=not (c.lines[3]&1) and c.c.get(TMR4-16)&0x807a==0x800a
        value=c.c.get(TMR4)
        valid=opened and prev is not None and value>=prev
        delta=value-prev if valid else None
        prev=value if opened else None
        zeros=zeros+1 if delta==0 else 0
        return delta
    for j in range(64):
        khz=rng.choice([1900,7100,14050,28500,50500])
        r.frequency_khz=khz
        n=rng.randrange(9,31)
        live=[sample() for _ in range(n)]
        assert any(live) and not any(x==0 for x in live[1:]),(i,j,live)
        r.frequency_khz=0
        delay=None
        for k in range(1,13):
            sample()
            if zeros>=2 and delay is None:delay=k
        assert delay is not None,(i,j)
        rows.append([i,j,khz,n,sum(x is None for x in live),delay/2])
    assert r.get(135)>1 and not r.contacts() and not r.m.report()['fault'] and not r.p.report()['fault']
    assert saved==bytes(r.m.ee) and not r.m.panel_bus.overrun
    # An independent reset is an unknown interval. Discard all observations.
    side=1+i%2
    r.reset_cpu(side,independent=True)
    r.advance(140)
    assert r.m.lines[5]&2 and not r.contacts() and saved==bytes(r.m.ee)
    return rows


if __name__=='__main__':
    with ProcessPoolExecutor(5) as pool,open(sys.argv[1],'w',newline='') as f:
        out=csv.writer(f,lineterminator='\n')
        out.writerow('profile burst khz live_ticks invalid_ticks quiet_ms'.split())
        for data in pool.map(run,range(37)):
            out.writerows(data)
            f.flush()

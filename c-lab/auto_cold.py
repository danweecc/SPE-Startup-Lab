"""Synthetic common reset, logic rail and oscillator. No boot ROM simulation."""
from autonomous import Pair, catalog
from pin_supply import Supply
from lab import IO
import csv,sys
from concurrent.futures import ProcessPoolExecutor


class ColdBoard:
    def __init__(self,i):
        self.i=i
        self.image=None
        self.pair=None
        self.logic_mv=self.lock_ticks=0
        self.supply=Supply(i)

    def tick(self,power,clock=True):
        # Half-millisecond ticks. Deliberately illustrative ramp and holdoff.
        self.logic_mv=max(0,min(3300,self.logic_mv+(150 if power else -300)))
        if self.logic_mv<3000 or not clock:
            if self.pair:
                self.image=bytes(self.pair.m.ee)
                self.pair=None
            self.lock_ticks=0
            return
        if not self.pair:
            self.lock_ticks+=1
            if self.lock_ticks<8:
                return
            self.pair=Pair(self.i,cold=True,journal=True,restart=self.image)
        self.pair.advance(1,stimulus=self.supply)


def run(i):
    b=ColdBoard(i)
    for _ in range(45):
        b.tick(True,False)
        assert b.pair is None
    results=[]
    for n in range(2):
        for k in range(500):
            b.tick(True)
            r=b.pair
            if r and r.get(60) and r.m.report()['state']==10 and r.get(1008):
                break
        assert k<499 and not r.contacts() and r.m.lines[5]&2 and r.p.lines[1]&49152==49152
        assert not b.supply.target and r.get(139)==2 and not r.m.changes
        for c in r.m,r.p:
            assert c.wdt_feeds and not c.report()['fault'] and c.c.get(IO+0xf000)&0x180000==0x80000
            assert c.c.get(IO+0x9000)&0x8000 and c.clock_writes
        results.extend([(k+1)/2,r.wire.stats['frames']])
        if n==0:
            first=r
            for _ in range(40):
                b.tick(False)
            assert b.pair is None and not b.logic_mv
        else:
            assert r.m is not first.m and r.p is not first.p and bytes(r.m.ee)==first.base
    return [i,catalog()[i]['name'],*results]


if __name__=='__main__':
    with ProcessPoolExecutor(7) as pool,open(sys.argv[1],"w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("profile build clock_return_ms frames cold_ms cold_frames".split())
        for row in pool.map(run,range(37)):
            w.writerow(row)
            f.flush()

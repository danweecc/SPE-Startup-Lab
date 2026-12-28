"""Shadow cycle accounting. Never interferes with device scheduling."""
from collections import OrderedDict
from dataclasses import dataclass
from unicorn import UC_HOOK_BLOCK,UC_HOOK_MEM_READ,UC_HOOK_MEM_WRITE
from continuous import IO


@dataclass(frozen=True)
class Costs:
    line_bytes:int=16
    lines:int=16
    flash_wait:int=3
    redirect:int=2
    sfr_wait:int=2
    irq_entry:int=6


class Cycles:
    def __init__(self,c,cost=Costs()):
        self.c=c
        self.cfg=cost
        self.cache=OrderedDict()
        self.next_pc=None
        self.redirects=self.misses=self.fetch=self.sfr=0
        c.dispatch.profile()
        c.u.hook_add(UC_HOOK_BLOCK,self.block)
        c.u.hook_add(UC_HOOK_MEM_READ|UC_HOOK_MEM_WRITE,self.bus,begin=IO,end=IO+0x8ffff)
        c.u.ctl_flush_tb()

    def bus(self,*args):
        self.sfr+=1

    def block(self,u,pc,size,data):
        if self.c.dispatch.paused:return
        self.redirects+=int(self.next_pc is not None and pc!=self.next_pc)
        self.next_pc=pc+size
        k=self.cfg
        for line in range(pc//k.line_bytes,(pc+size-1)//k.line_bytes+1):
            self.fetch+=1
            if line in self.cache:
                self.cache.move_to_end(line)
            else:
                self.misses+=1
                self.cache[line]=1
                if len(self.cache)>k.lines:self.cache.popitem(last=False)

    def sample(self):
        k=self.cfg
        instructions=self.c.dispatch.clock
        extra=self.sfr*k.sfr_wait+self.redirects*k.redirect+sum(self.c.irqs.values())*k.irq_entry
        return (instructions,instructions+extra,instructions+extra+self.misses*k.flash_wait,
                instructions+extra+self.fetch*k.flash_wait,self.misses,self.sfr,self.redirects)


def workload(i,ticks_per_bit=0):
    from autonomous import Pair
    from radio_frames import frame
    from oscillator import PLL
    r=Pair(i,graphics=True,journal=True,events=True,clocks=(PLL(ppm=-30),PLL(ppm=30)))
    r.m.storage.ticks_per_bit=ticks_per_bit
    r.advance(350)
    for key in (17,17,16,17):
        r.key(key)
        r.advance(36)
    r.key(17)
    r.key(160)
    for line in r.p.serial:line.send(frame(dict(radio='ICOM',model_code=''),14050),9600)
    return r


def measure(i):
    r=workload(i)
    probes=[Cycles(c) for c in (r.m,r.p)]
    samples=[[],[]]
    for _ in range(48):
        start=[p.sample() for p in probes]
        r.advance(1)
        for p,a,rows in zip(probes,start,samples):
            rows.append([b-x for b,x in zip(p.sample(),a)])
    assert not r.m.report()['fault'] and not r.p.report()['fault']
    result=[]
    for side,rows in enumerate(samples,1):
        maxima=[max(col) for col in zip(*rows)]
        result.append([i,side,*maxima,sum(row[2]>36000 for row in rows),sum(row[2] for row in rows)//len(rows)])
    return result


if __name__=='__main__':
    import sys,csv
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(3) as pool,open(sys.argv[1],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id cpu instructions warm modeled cold misses sfr redirects over_slots mean_cycles'.split())
        for rows in pool.map(measure,range(37)):
            w.writerows(rows)
            f.flush()

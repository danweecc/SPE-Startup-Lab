"""Profile actual reset-to-idle separately from 500 us dispatch intervals."""
import csv,sys,build
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from autonomous import Pair
from oscillator import PLL
from cycle_model import Cycles,Costs,OrderedDict,IO,UC_HOOK_BLOCK,UC_HOOK_MEM_READ,UC_HOOK_MEM_WRITE


class Reset(Cycles):
    def __init__(self,c):
        self.cfg=Costs()
        self.cache=OrderedDict()
        self.c=c
        self.next_pc=None
        self.count=self.redirects=self.misses=self.fetch=self.sfr=0
        self.hooks=[c.u.hook_add(UC_HOOK_BLOCK,self.block),
                    c.u.hook_add(UC_HOOK_MEM_READ|UC_HOOK_MEM_WRITE,self.bus,begin=IO,end=IO+0x8ffff)]
    def block(self,u,pc,size,data):
        if not self.c.defer_start:return
        self.count+=size//4
        self.redirects+=self.next_pc is not None and self.next_pc!=pc
        self.next_pc=pc+size
        k=self.cfg
        for line in range(pc//k.line_bytes,(pc+size-1)//k.line_bytes+1):
            if line in self.cache:self.cache.move_to_end(line)
            else:
                self.misses+=1
                self.cache[line]=1
                if len(self.cache)>k.lines:self.cache.popitem(last=False)
    def bus(self,*args):
        if self.c.defer_start:self.sfr+=1
    def finish(self):
        for hook in self.hooks:self.c.u.hook_del(hook)
        return self.count+self.redirects*self.cfg.redirect+self.misses*self.cfg.flash_wait+self.sfr*self.cfg.sfr_wait


def trial(task):
    i,ticks,folder=task
    build.OUT=Path(folder)
    r=Pair(i,graphics=True,journal=True,events=True,clocks=(PLL(ppm=-30),PLL(ppm=30)))
    r.m.storage.ticks_per_bit=ticks
    reset=Reset(r.m)
    while r.m.defer_start and r.n<16:r.advance(1)
    assert not r.m.defer_start
    boot=reset.finish()
    monitor=Cycles(r.m)
    rows=[]
    seen=[0]*4
    while r.n<2000 and (r.n<450 or not seen[3]):
        old=monitor.sample()[2]
        r.advance(1)
        rows.append((monitor.sample()[2]-old,r.n))
        for k,v in enumerate((r.get(38),r.get(60),r.get(252),r.get(253))):
            if v and not seen[k]:seen[k]=r.n
    assert not r.m.report()['fault'] and not r.p.report()['fault'] and not r.contacts()
    return [i,ticks,boot,*max(rows),sum(x>=28800 for x,n in rows),*seen,r.get(252),r.get(254),r.m.eeops['r']]


if __name__=='__main__':
    with ProcessPoolExecutor(7) as pool,open(sys.argv[1],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id ticks_per_bit reset_cycles peak tick at_or_above_400us config route lcd_start first_frame phase visible reads'.split())
        results=[]
        for row in pool.map(trial,[(i,t,sys.argv[2]) for t in (96,0) for i in range(37)]):
            w.writerow(row)
            results.append(row)
            f.flush()
        assert all(row[2]<28800 and not row[5] and all(row[6:10]) and row[11] in (1,2) for row in results)

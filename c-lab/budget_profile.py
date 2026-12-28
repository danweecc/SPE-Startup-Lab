"""Exclusive per-symbol contributions to the CPU1 slot cost in cycle_model."""
from bisect import bisect_right
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import csv,sys
import build
from cycle_model import Cycles,workload


class Profile(Cycles):
    def __init__(self,c):
        with build.image_file("1graphic").open("rb") as f:
            symbols=build.ELFFile(f).get_section_by_name('.symtab')
            self.functions=sorted((s['st_value'],s['st_size'],s.name) for s in symbols.iter_symbols()
                                  if s['st_info']['type']=='STT_FUNC' and s['st_size'])
        self.keys=[s[0] for s in self.functions]
        self.labels={}
        self.total=Counter()
        self.name='assembly'
        super().__init__(c)

    def block(self,u,pc,size,data):
        if self.c.dispatch.paused:return
        if pc not in self.labels:
            addr,n,name=self.functions[bisect_right(self.keys,pc)-1]
            self.labels[pc]=name if addr<=pc<addr+n else 'assembly'
        self.name=self.labels[pc]
        old=self.misses
        jump=pc!=self.next_pc and self.next_pc is not None
        super().block(u,pc,size,data)
        self.total[self.name]+=size//4+self.cfg.redirect*jump+(self.misses-old)*self.cfg.flash_wait

    def bus(self,*args):
        super().bus(*args)
        self.total[self.name]+=self.cfg.sfr_wait


def run(task):
    i,folder,slots=task
    build.OUT=Path(folder)
    r=workload(i)
    p=Profile(r.m)
    rows=[]
    for slot in range(slots):
        p.total.clear()
        irqs=sum(r.m.irqs.values())
        t=p.sample()
        r.advance(1)
        p.total['irq_entry']=(sum(r.m.irqs.values())-irqs)*p.cfg.irq_entry
        end=p.sample()
        cycles=end[2]-t[2]
        assert cycles==sum(p.total.values()),(i,slot,cycles,p.total)
        rows.append((cycles,slot,end[0]-t[0],p.total.copy()))
    assert not any(c.report()['fault'] for c in (r.m,r.p))
    peak=max(rows)
    return [i,*peak[:3],sum(x[0]>36000 for x in rows),sum(x[0] for x in rows)//slots],peak[3],rows


if __name__=='__main__':
    path=Path(sys.argv[1])
    with ProcessPoolExecutor(7) as pool,open(path.with_suffix('.csv'),'w',newline='') as dest,open(str(path)+'-functions.csv','w',newline='') as detail:
        w,d=[csv.writer(f,lineterminator='\n') for f in (dest,detail)]
        w.writerow('id peak slot instructions over mean'.split())
        d.writerow('id symbol peak_slot_cost max_any_slot total'.split())
        for summary,costs,rows in pool.map(run,[(i,sys.argv[2],int(sys.argv[3])) for i in range(37)]):
            w.writerow(summary)
            for name in sorted(set().union(*(row[3] for row in rows))):
                v=[row[3][name] for row in rows]
                d.writerow([summary[0],name,costs[name],max(v),sum(v)])
            dest.flush()
            detail.flush()

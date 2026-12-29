"""Sequential replay from a common powered checkpoint, no hardware access."""
import csv,sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from oscillator import PLL,domains
from interrupt_budget import InterruptBudget, CaptureBudget
from capture_load import OUT
from rf_gate import keyed,Checkpoint,jobs

def run(job,merge=False):
    r=keyed(job)
    m=r.m
    with (OUT/'ic1.csv').open() as f:
        addr=next(int(x['frequency'],16) for x in csv.DictReader(f) if x['build']==job[1])
    if merge:
        with (OUT.parent/'port-study/vectors.csv').open() as f:
            row=next(x for x in csv.DictReader(f) if x['build']==job[1] and x['cpu']=='M' and x['vector']=='5')
        pcs=[0x2a0,0x2a4,*range(int(row['entry'],16),int(row['first_eret'],16)+4,4)]
    cp=Checkpoint(r)
    def replay(freq,cost,d=8,mult=18,steps=900):
        cp.restore()
        r.delta=3600
        r.plant.khz=freq
        r.board.divider.divide=d
        r.clocks=domains([PLL(multiply=mult,start_us=0,lock_us=0)]*2)
        for chip,clock in zip((m,r.p),r.clocks):
            clock.advance(0)
            chip.domain=clock
            chip.irq_budget=InterruptBudget(cost if chip is m else 0)
        if merge:m.irq_budget=CaptureBudget(pcs,flash_wait=cost)
        start=len(m.tx[1])
        first=0
        r.command(128)
        for j in range(steps):
            r.step()
            if not first and len(m.tx[1])>start:first=(j+1)*100
        a=m.irq_budget
        if merge:
            return [job[1],freq,cost,a.transitions,a.entries,a.repend,a.cold,a.cycles,a.irq,a.capacity,first,len(m.tx[1])-start]
        return [job[1],freq,d,mult*4,cost,int.from_bytes(m.u.mem_read(addr,4),'little'),
                a.cycles,a.irq,a.capacity,a.starved,first,len(m.tx[1])-start,
                m.c.get(0x1f800000+0x6040)]
    if merge:return [replay(f,w) for f in (1850,7140,50500) for w in (0,3)]
    return ([replay(f,c) for f in (0,1850,7140,50500) for c in (0,45) if f or not c]+
            [replay(7140,0,d,k,420) for d in (4,8) for k in (15,16,18,20) if (d,k)!=(8,18)])

if __name__=='__main__':
    from functools import partial
    merge='--merge' in sys.argv
    with ProcessPoolExecutor(6) as pool,(OUT/('irq-merge.csv' if merge else 'irq-clock.csv')).open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('build khz waits edges entries repend cold cycles charged capacity first_tx_us bytes'.split() if merge else 'build khz divide mhz edge_cost ram_khz cycles irq_cycles fg_budget exhausted first_tx_us bytes brg'.split())
        for group in pool.map(partial(run,merge=merge),jobs(Path(sys.argv[1]))):
            w.writerows(group)
            f.flush()

"""Sample stock commands together under sustained synthetic detector readings."""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from rf_gate import keyed, state, jobs, Checkpoint

SIGNALS="RF1 KIN KOUT RF0 RA7 L C side filter ant ALC_RG P0 inhibit".split()


def sample(job):
    _,name,*_=job
    rig=keyed(job)
    snap=Checkpoint(rig)
    m,p=rig.m,rig.p
    rows=[]
    for target in (7160,14060):
        snap.restore()
        with rig.cores(False):
            rig.plant.khz=target
            old=None
            start=rig.elapsed
            for n in range(7001):
                if n:
                    rig.step()
                current=(*state(rig,name.endswith('.pk1')),m.lines.get(6,0)&3,
                         m.pots[0],(p.lines.get(1,0)>>14)&3)
                if current!=old or n==7000:
                    edge='start' if old is None else '+'.join(
                        k for k,x,y in zip(SIGNALS,old,current) if x!=y) or 'end'
                    rows.append([name,target,(rig.elapsed-start)//36,edge,*current])
                    old=current
    return rows


if __name__=='__main__':
    with ProcessPoolExecutor(7) as pool,open(sys.argv[2],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['build','target','us','event',*SIGNALS])
        for rows in pool.map(sample,jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()

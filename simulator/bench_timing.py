"""Stock paired LCD, gated counter and capture comparison. No hardware I/O."""
from concurrent.futures import ProcessPoolExecutor
from time import perf_counter
from pathlib import Path
from hashlib import sha256
import argparse
import os
from unicorn import UC_HOOK_MEM_READ
from continuous import IO
from fidelity_run import ROOT, resolve, save
from flash import stock_catalog, load

from rx28 import configured
from t6963 import Link


class CounterSource:
    khz = 14050
    drive = True
    forward = True

    def update(self,r):
        r.board.inject(self)


def run(task):
    i,name,path=task
    images=load(path)
    result=[]
    for timed in (False,True):
        r=configured((i,name,*images),cat=False,tuner=True)
        m,p=r.m,r.p
        m.adc[5]=p.adc[0]=p.adc[8]=75
        d=Link(m,leader_time=True).lcd if timed else None
        t4=[]
        def read(u,op,a,size,value,data):
            t4.append(m.c.get(a))
        m.u.hook_add(UC_HOOK_MEM_READ,read,begin=IO+0xc10,end=IO+0xc10)
        start=perf_counter()
        with r.cores(False):
            r.advance(3000)
            if 'CAT NONE' in ' '.join(m.screen()):
                r.advance(9000)
            before=' '.join(m.screen())
            r.command(128)
            r.advance(r.time+300)
            r.press(17)
            r.advance(r.time+350)
            menu=' '.join(m.screen())
            elapsed=perf_counter()-start
            r.press(12)
            r.advance(r.time+1500)
            r.press(13)
            r.advance(r.time+750)
            p.adc[1:3]=[480,530 if name.endswith(('pk4','pk5')) else 20]
            r.setptt(1)
            r.advance(r.time+160)
            m.adc[:5]=[180,8,180,8,100]
            r.board.counter=True
            capture=r.board.divider.observe_ic1()
            r.plant=CounterSource()
            r.setptt(1)
            r.advance(r.time+450)
            m.adc[:5]=[0]*5
            r.plant.forward=False
            r.setptt(0)
            r.advance(r.time+250)
        windows=r.board.divider.windows
        result.append([i,name,int(timed),round(elapsed,4),int('Standby' in before),
                       int('SETUP' in menu),len(m.tx[1]),sha256(m.tx[1]).hexdigest(),
                       *([d.polls,d.busy,d.early] if timed else ['','','']),
                       len(windows),max((x[2] for x in windows),default=0),
                       capture.edges,len(t4),max(t4,default=0)])
    print(i,result[1][4:7],result[1][8:],flush=True)
    return result


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('out',type=Path)
    ap.add_argument('--library',type=Path,action='append',default=[])
    ap.add_argument('--workers',type=int,default=4)
    ap.add_argument('--ids',type=int,nargs='+')
    args=ap.parse_args()
    os.environ['SPE_FAST']='native'
    os.environ.pop('SPE_LCD_HZ',None)
    jobs=[(r['id'],r['name'],resolve(r,[ROOT/'firmware',*args.library]))
          for r in stock_catalog() if not args.ids or r['id'] in args.ids]
    with ProcessPoolExecutor(args.workers) as pool:
        rows=[row for result in pool.map(run,jobs) for row in result]
    save(args.out,'id name timed wall_s standby setup reply_bytes reply_sha256 polls busy early windows max_edges ic1_edges tmr4_reads tmr4_max',rows)

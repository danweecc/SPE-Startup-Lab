"""Offline IC1, T4 and activity latch comparison. Times in 100 us steps."""
import csv,sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from unicorn.mips_const import UC_MIPS_REG_GP
from rf_gate import keyed,dis,jobs
OUT=Path(__file__).resolve().parents[1]/'hardware'/'bounds-study'


def run(job):
    _,name,a,_=job
    with (OUT.parent/'port-study/vectors.csv').open() as f:
        vec=next(r for r in csv.DictReader(f) if r['build']==name and r['cpu']=='M' and r['vector']=='5')
    z=dis(a)
    r=keyed(job)
    m=r.m
    gp=m.u.reg_read(UC_MIPS_REG_GP)&65535
    def addr(pc):
        return gp+int(z[pc].split()[-1].split('(')[0],0)
    def mem(loc,n):
        return int.from_bytes(m.u.mem_read(loc,n),'little')
    pc=int(vec['entry'],16)+68
    reload=int(z[pc-4].split()[-1],0)
    tick=addr(pc)
    k=m.rf_profile['read']
    fk=k+(8 if reload==2 else 4)
    freq=addr(fk)
    flag=addr(fk+48)
    assert z[pc].startswith('sh ') and addr(fk+44)==tick and addr(fk+80)==flag
    assert '0x1034' in z[pc-8] and z[fk].startswith('sw ')
    io=0x1f800000
    config=[name,hex(m.c.get(io+0x2000)),hex(m.c.get(io+0xc00)),hex(pc),reload,hex(tick),hex(flag),hex(freq)]
    data=[]
    def first(seq,j,test=bool):
        return next((i+1 for i,t in enumerate(seq) if test(t[j])),None)
    def advance(on,n):
        r.plant.forward=on
        before=m.irqs[5]
        log=[]
        for _ in range(n):
            r.step()
            log.append((m.irqs[5]-before,mem(tick,2),mem(flag,1),mem(freq,4),m.c.get(io+0xc10)))
        return log
    with r.cores(False):
        r.plant.khz=7140
        advance(False,270)
        period=45 if reload==2 else 90
        origin=r.elapsed
        for length in (240,2,10,30):
            for trial in range(period):
                advance(False,(trial-(r.elapsed-origin)//3600)%period)
                gate=m.lines[3]&1
                on=advance(True,length)
                off=advance(False,271)
                data.append([name,length,trial,gate,first(on,0),first(on,4),first(on,3),
                    first(on,3,lambda x:x==7140),on[-1][2],on[-1][3],
                    first(off,1,lambda x:x==0),first(off,2,lambda x:x==0),
                    first(off,3,lambda x:x==0),max(t[3] for t in on+off),
                    sum(bool(t[3]) for t in off),first(on+off,0),first(on+off,3)])
    return config,data


if __name__=='__main__':
    with ProcessPoolExecutor(7) as pool,(OUT/'ic1.csv').open('w',newline='') as f,(OUT/'bursts.csv').open('w',newline='') as g:
        w=csv.writer(f,lineterminator='\n')
        u=csv.writer(g,lineterminator='\n')
        w.writerow('build IC1CON T4CON reload_pc ticks countdown valid frequency'.split())
        u.writerow('build length trial reset first_irq first_count first_khz exact_khz end_valid end_khz countdown_zero valid_zero khz_zero peak_khz off_nonzero irq_any khz_any'.split())
        for config,data in pool.map(run,jobs(Path(sys.argv[1]))):
            w.writerow(config)
            u.writerows(data)
            f.flush()
            g.flush()

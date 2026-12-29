"""Trace coalesced original application execution. Counts are not CPU cycles."""
from pathlib import Path
import sys,csv
from concurrent.futures import ProcessPoolExecutor
from unicorn import UC_HOOK_CODE
from rf_gate import keyed,Checkpoint,jobs,dis

OUT=Path(__file__).resolve().parents[1]/'hardware'/'bounds-study'
FREQ=(1850,7140,14050,28500,50500,70200)

def run(job):
    _,name,buf,_=job
    with (OUT.parent/'port-study/vectors.csv').open() as f:
        record=next(r for r in csv.DictReader(f) if r['build']==name and r['cpu']=='M' and r['vector']=='5')
    entry=int(record['entry'],16)
    end=int(record['first_eret'],16)
    z=dis(buf)
    assert z[0x2a0].startswith('j ') and z[0x2a4].startswith('nop')
    assert z[end].startswith('eret')
    path=[0x2a0,0x2a4,*range(entry,end,4)]
    clear=next(pc for pc in path if '0x1034(' in z[pc])
    assert not any('0x2010(' in z[k] for k in path)
    rig=keyed(job)
    m=rig.m
    ipc=lambda v:(m.c.get(0x1f881090+16*(v//4))>>(8*(v%4)))&31
    priority=[ipc(v)>>2 for v in (5,0,31,24)]
    snapshot=Checkpoint(rig)
    n=count=0
    def trace(u,pc,size,_):
        nonlocal n,count
        pc-=0x9d000000
        if pc==0x2a0 or n:
            assert pc==path[n],(name,n,pc)
            n+=1
            if n==len(path):
                n=0
                count+=1
    for a,b in [(0x2a0,0x2a4),(entry,end-4)]:
        m.u.hook_add(UC_HOOK_CODE,trace,begin=0x9d000000+a,end=0x9d000000+b)
    m.u.ctl_flush_tb()
    rows=[]
    for freq,us in [(f,100) for f in FREQ]+[(7140,50),(7140,500)]:
        snapshot.restore()
        rig.delta=us*36
        rig.plant.khz=freq
        cap=rig.board.divider.observe_ic1()
        count=n=0
        base=[m.irqs[v] for v in (5,0,31)]
        with rig.cores(False):
            for _ in range(18000//us):rig.step()
        actual=[m.irqs[v]-v0 for v,v0 in zip((5,0,31),base)]
        assert actual[0]==count and not n,(name,actual,count)
        rows.append([name,freq,us,m.rf_profile['low']//2,*priority,
                     len(path)+1,path.index(clear)+1,*actual,cap.edges,cap.dropped])
    return rows

if __name__=='__main__':
    with ProcessPoolExecutor(6) as pool,(OUT/'ic1-execution.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('build khz slice_us gate_ms ic1_ipl core_ipl spi_ipl uart_ipl instructions clear_at services core_services spi_services edges fifo_dropped'.split())
        for rows in pool.map(run,jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()

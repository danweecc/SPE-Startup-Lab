"""Replay the 5 W 7.025 MHz stock comparison and measure dwell, not just exit."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys
from efhw_bench import jobs, stock_start, stock, ROOT, SWEEP, Sweep
from efhw_bridge_report import read,write
from plant import swr


def trial(task):
    previous,path = task
    job=next(jobs(path))
    assert job[0]==int(previous['id'])
    rig=stock_start(job)
    held=[]
    def sample(r,ms,state,cmd):
        q=r.plant
        if not q.forward or state>=9 or not (r.m.c.get(r.m.rf['enable'])&255):
            return
        if not held or held[-1][0]!=q.lc or ms-held[-1][2]>.5:
            held.append([tuple(q.lc),ms,ms,swr(q.z)])
        held[-1][2]=ms
    result=stock(rig,2,7025,Sweep(SWEEP).impedance(7025),web_bridge=True,response='combined',trace=sample)
    assert list(map(str,result))==[previous[k] for k in
        'state outcome ms final transitions bits writes first_ms L C side'.split()],(previous,result)
    stable=[v for v in held if v[2]-v[1]+.5>=20]
    best=min(stable,key=lambda v:v[3])
    row=dict(id=job[0],build=path.name,ms=result[2],minimum=round(min(t[3] for t in held),6),
             best_held=round(best[3],6),start=best[1],dwell=best[2]-best[1]+.5,
             best_lc='/'.join(map(str,best[0])),last_active=round(held[-1][3],6),
             final=result[3],final_lc='/'.join(map(str,result[-3:])),writes=result[6])
    print(row,flush=True)
    return row


if __name__=='__main__':
    extra=Path(sys.argv[1])
    files={p.name:p for p in (ROOT/'firmware').rglob('*.pk?')}
    files[extra.name]=extra
    previous=read(ROOT/'hardware/efhw-dynamic/runs.csv')
    tasks=[(r,files[r['build']]) for r in previous if r['engine']=='stock' and r['khz']=='7025']
    assert len(tasks)==38
    with ProcessPoolExecutor(int(sys.argv[3])) as pool:
        write(Path(sys.argv[2]),list(pool.map(trial,tasks)))

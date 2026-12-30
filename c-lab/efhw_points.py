"""Exact measured EFHW loads, nearest integer kHz for the firmware."""
from efhw_bench import SWEEP, Sweep, FIELDS, ROOT, jobs, stock_start, stock, replacement
from efhw_endpoint import PKG
from multiband_atu import BANDS
from plant import swr
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import csv, sys

def points():
    sweep=Sweep(SWEEP)
    assert len(sweep.freq)==5001 and not sweep.invalid
    for k,g in zip(sweep.freq,sweep.values):
        for band,(meters,lo,hi) in enumerate([*BANDS,(6,50000,54000),(60,5351.5,5366.5)]):
            if lo<=k<=hi and abs(g)<1:
                yield band,meters,round(k,1),round(k),50*(1+g)/(1-g)
                break

def batch(task):
    name,folder,index,rows=task
    path=folder/f'{name}-{index:03}.csv'
    done=set()
    if path.exists():
        with path.open() as src:
            done={int(r['khz']) for r in csv.DictReader(src)}
    if all(t[3] in done for t in rows):return index
    saved=stock_start(next(jobs(PKG))) if name=='stock' else None
    if not saved:
        from build import image_dirs
        from web_builds import folder as approved
        if name=='auto':
            image_dirs.set({k:approved("v0_25_0") for k in ("1","2")})
    with path.open('a',newline='') as dst:
        w=csv.writer(dst,lineterminator="\n")
        if not dst.tell():w.writerow(["MHz","band_m",*FIELDS])
        for band,meters,k,f,z in rows:
            if f in done:continue
            try:
                if saved:
                    data=stock(saved,band,f,z,web_bridge=True,response='combined')
                else:
                    data=replacement(7,f,z,graphics=True,stock_bridge="cpu1",response_seed=1)
            except RuntimeError as err:
                if 'Could not verify ANT1' not in str(err):raise
                data=['','unverified']+['']*9
            w.writerow([k/1000,meters,7,PKG.name,name,f,z.real,z.imag,round(swr(z),5),*data])
            dst.flush()
    return index

if __name__=='__main__':
    if not sys.argv[3:] or not set(sys.argv[3:]) <= {"stock","auto"}:
        raise SystemExit("Usage: efhw_points.py OUT WORKERS stock auto")
    folder=Path(sys.argv[1])
    folder.mkdir(exist_ok=True,parents=True)
    data=list(points())
    print(len(data),flush=True)
    tasks=[(name,folder,i,data[i::24]) for i in range(24) for name in sys.argv[3:]]
    with ProcessPoolExecutor(int(sys.argv[2])) as pool:
        for i in pool.map(batch,tasks):print(i,flush=True)

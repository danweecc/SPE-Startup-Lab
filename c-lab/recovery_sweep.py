"""Stratified offline rerun. Every archived frequency on every applicable profile."""
from sweep_pair import Sweep, replacement, ProcessPoolExecutor, csv, sys, Path
from functools import lru_cache

sweep=lru_cache(None)(Sweep)


def trial(task):
    i,f,path,k,*override=task
    z=sweep(path).impedance(f)
    sigma=(0,.55,1.25)[(i+k)%3]
    ppm=override[0] if override else (-50,0,50)[(i+k//3)%3]
    replay=[] if f in (14050,14282,21126) else False
    result=replacement(i,f,z,noisy=sigma,ppm=ppm,seed=i*1000+k if sigma else None,replay=replay)
    return [i,f,sigma,ppm,*result,*(replay or ['']*4)]


if __name__=='__main__':
    path,out=sys.argv[1:3]
    with open('../hardware/tr0003-study/comparison.csv') as src:
        pairs=[(int(x['profile']),int(x['khz'])) for x in csv.DictReader(src)]
    assert len(set(pairs))==3348
    done=set()
    if Path(out).exists():
        with open(out) as src:
            prior=csv.DictReader(src)
            keep=[r for r in prior if r['outcome']!='limit']
            done={(int(x['id']),int(x['khz'])) for x in keep}
        tmp=Path(out).with_suffix('.tmp')
        with tmp.open('w',newline='') as dst:
            w=csv.DictWriter(dst,prior.fieldnames,lineterminator='\n')
            w.writeheader()
            w.writerows(keep)
        tmp.replace(out)
    tasks=[(i,f,path,k) for k,f in enumerate(sorted({v for _,v in pairs},key=lambda v:abs(v-14050)))
           for i,v in pairs if v==f and (i,f) not in done]
    if len(sys.argv)>3:
        with open(sys.argv[3]) as src:
            original=list(csv.DictReader(src))
            affected={(int(x['id']),int(x['khz'])) for x in original
                      if x['outcome'] in ('cancelled','no-search')}
        if '--cross' in sys.argv:
            affected_before_cross=affected
            frequencies={f for _,f in affected}
            affected={t[:2] for t in tasks if t[1] in frequencies}
            prior_failures=affected_before_cross
            tasks.sort(key=lambda t:t[:2] not in prior_failures)
        tasks=[(*t,int(sys.argv[4]) if len(sys.argv)>4 else 0) for t in tasks if t[:2] in affected]
    with ProcessPoolExecutor(6 if len(sys.argv)>3 else 10) as pool,open(out,'a',newline='') as dst:
        w=csv.writer(dst,lineterminator='\n')
        if not dst.tell():
            w.writerow('id khz sigma ppm fault outcome ms swr changes bits writes first_ms L C side recalled status fault2 recall_writes'.split())
        for row in pool.map(trial,tasks):
            w.writerow(row)
            dst.flush()

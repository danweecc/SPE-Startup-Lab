"""Offline original-pair sweep. Times relative to 14.060 command."""
from stock_pickup import keyed,state,jobs,OUT,csv,sys,Path,ProcessPoolExecutor,Checkpoint

def run(job):
    name=job[1]
    r=keyed(job)
    with (OUT/'destination.csv').open() as f:
        row=next(x for x in csv.DictReader(f) if x['build']==name and x['target']=='14060' and x['case']=='mid')
    addr=int(row['row_addr'],16)
    first=int(row['baseline_us'])//100
    start=Checkpoint(r)
    def trial(base,khz,delay):
        base.restore()
        with r.cores(False):
            for j in range(delay+8000):
                if j==delay:r.plant.khz=khz
                r.step()
        return state(r,name.endswith('.pk1'))[8],r.m.c.get(addr)&65535
    targets=(3600,7140,21200,28500,50500)
    ref={k:trial(start,k,0) for k in targets}
    start.restore()
    r.plant.khz=14060
    with r.cores(False):
        for _ in range(first):r.step()
    cp=Checkpoint(r)
    out=[]
    def check(k,d):
        actual=trial(cp,k,d)
        out.append([name,k,d*100,*actual,*ref[k]])
        return actual[0]!=ref[k][0]
    for k in targets:
        stale=check(k,1)
        late=check(k,250)
        if k==3600 and stale and not late:
            lo,hi=1,250
            while hi-lo>1:
                mid=(lo+hi)//2
                if check(k,mid):lo=mid
                else:hi=mid
            for d in (50,100,150,200):
                if not any(x[1]==k and x[2]==d*100 for x in out):check(k,d)
    return out

if __name__=='__main__':
    with ProcessPoolExecutor(8) as pool,(OUT/'filter-window.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('build khz delay_us filter row direct_filter direct_row'.split())
        for data in pool.map(run,jobs(Path(sys.argv[1]))):
            w.writerows(data)
            f.flush()

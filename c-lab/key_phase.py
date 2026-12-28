"""Repeated silent key/unkey trials with fixed mechanical guard times."""
from joint_trials import ready, catalog, ProcessPoolExecutor
import csv, sys


def trial(i):
    r=ready(i)
    out=[]
    for k in range(10):
        r.advance((k-r.n)%10)
        r.p.port[5]=0
        change=r.trace(100)
        assert [x[1] for x in change if x[1] in (1,)]==[1],change
        t0=change[0][0]-1
        times=[next(t for t,v,b,m in change if cond(v,b,m)) for cond in (
            lambda v,b,m:v==1,lambda v,b,m:v==3,lambda v,b,m:not b,lambda v,b,m:m==1)]
        assert times[1]-times[0]>=27 and times[2]-times[1]>=27 and times[3]-times[2]>=8
        assert all(m==3 or (v==3 and not b) for t,v,b,m in change)
        r.p.port[5]=4096
        off=r.trace(100)
        assert off[-1][1:]==(0,1,3) and not r.m.report()['fault'] and not r.p.report()['fault']
        out.append([i,catalog()[i]['name'],k,*[(t-t0)/2 for t in times],(next(t for t,v,b,m in off if m==3)-off[0][0]+1)/2])
    return out


if __name__=='__main__':
    with ProcessPoolExecutor(7) as pool,open(sys.argv[1],"w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("profile build phase kout_ms kin_ms bias_ms release_ms mute_ms".split())
        for result in pool.map(trial,range(37)):
            w.writerows(result)
            f.flush()

"""Stop each processor at four keying phases. Never reset the latched outputs."""
from autonomous import Pair,catalog
from concurrent.futures import ProcessPoolExecutor
import csv,sys

def run(job):
    i,side,delay=job
    r=Pair(i)
    m,p=r.m,r.p
    r.advance(265)
    r.key(13)
    r.advance(20)
    level=r.get(960)
    assert level
    volts=((300,350,480),(360,441,503),(320,380,480))[min(2,r.family-1)][level-1]
    p.adc[1]=round(volts/0.782)
    r.advance(100)
    assert r.get(1004)==level
    p.port[5]=0
    r.advance(delay)
    before=(r.contacts(),m.lines[5]>>1&1,p.lines[1]>>14&3)
    (m if side==1 else p).halted=True
    events=r.trace(48)
    peer=(p if side==1 else m)
    assert peer.report()["fault"]&1,(job,events,peer.report())
    assert (events[-1][3]==3 if side==1 else events[-1][2]==1),(job,events)
    assert not m.changes and not p.changes
    return [i,catalog()[i]["name"],side,delay/2,*before,*events[-1][1:],
            int(any(b==0 and mask!=3 for _,_,b,mask in events)),peer.report()["fault"]]

if __name__=="__main__":
    with ProcessPoolExecutor(9) as pool,open(sys.argv[1],"w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("profile build halted_cpu delay_ms transfer rf1 mask final_transfer final_rf1 final_mask both_released peer_fault".split())
        for row in pool.map(run,((i,c,d) for i in range(37) for c in (1,2) for d in (12,42,64,90))):
            w.writerow(row)
            if row[3]==45:print(*row[:4],flush=True)

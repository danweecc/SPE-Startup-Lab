"""Measure warmup and periodic telemetry during a paced journal commit."""
from autonomous import Pair
from oscillator import PLL
from budget_profile import Profile
from concurrent.futures import ProcessPoolExecutor
from radio_frames import frame
from binascii import crc_hqx
import csv,sys


def trial(i, observer=None):
    r=Pair(i,graphics=True,journal=True,events=True,clocks=(PLL(ppm=-30),PLL(ppm=30)))
    r.m.storage.ticks_per_bit=96
    # Begin after both oscillators have started so ELF hooks survive reset.
    r.advance(16)
    p=Profile(r.m)
    warm=[]
    busy=[]
    def sample(dst):
        p.total.clear()
        old=p.sample()[2]
        if observer:observer.before(r,p)
        r.advance(1)
        if observer:observer.after(r,p,p.sample()[2]-old)
        dst.append((p.sample()[2]-old,r.n,p.total.most_common(2)))
    if observer:
        r.advance(334)
        warm.append((0,0,[("unmeasured",0)]))
    else:
        for _ in range(334):sample(warm)
    for k in (17,17,16,17):
        r.key(k)
        r.advance(36)
    r.key(17)
    mark=len(r.m.tx[1])
    for t in range(320):
        if t%20==0:
            r.key(160)
            for line in r.p.serial:line.send(frame(dict(radio='ICOM',model_code=''),14050),9600)
        sample(busy)
    tx=bytes(r.m.tx[1][mark:])
    pos=frames=0
    while True:
        start=tx.find(b'SP\x01\x01',pos)
        if start<0:break
        end=start+18+int.from_bytes(tx[start+4:start+6],'little')
        assert end+2<=len(tx) and crc_hqx(tx[start:end],65535)==int.from_bytes(tx[end:end+2],'little')
        pos=end+2
        frames+=1
    assert frames==16 and r.get(132)==(observer.commits if observer else 1) and r.m.report()['fault']==(observer.expected if observer else 0) and not r.p.report()['fault'],(i,frames,r.get(132),r.m.report())
    if observer:observer.finish(r)
    return [i,frames,*[a for dst in (warm,busy) for a in (*max(dst)[:2],sum(x[0]>36000 for x in dst),max(dst)[2][0][0])]]


if __name__=='__main__':
    with ProcessPoolExecutor(5) as pool,open(sys.argv[1],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id frames warm_peak warm_tick warm_over warm_top busy_peak busy_tick busy_over busy_top'.split())
        for row in pool.map(trial,range(37)):
            w.writerow(row)
            f.flush()

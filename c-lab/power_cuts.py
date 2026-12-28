"""Offline POR injection and torn ATU page trials. No changes to source images."""
import csv,sys
from concurrent.futures import ProcessPoolExecutor
from auto_probe import Pair,Probe,catalog
from pin_supply import Supply


def interrupted(image,addr,data,count):
    if addr%64 or len(data)!=64 or not 0<count<64:
        raise ValueError('Expected a torn aligned page')
    return image[:addr]+bytes(data[:count])+image[addr+count:]


def outside(e):
    return e[:0xc000]+e[0xe900:]


def trial(i):
    r=Pair(i,cold=True,journal=True)
    plant=Probe(i,82.8145+27.4115j)
    r.frequency_khz=14050
    r.advance(320,stimulus=plant)
    r.key(9)
    cuts={}
    original=r.m.storage.service
    def capture(c):
        if c.storage.pending:
            _,a,data=c.storage.pending
            if data:
                stage=('clear' if data==bytes([255])*64 else 'arm') if a==0xc040 else 'target' if a>=65536 else 'prepare'
                if stage not in cuts:
                    cuts[stage]=(bytes(c.ee),a,bytes(data))
        original(c)
    r.m.storage.service=capture
    for _ in range(4500):
        r.advance(1,stimulus=plant)
        if r.get(132): break
    assert r.get(132)==1 and set(cuts)=={'prepare','arm','target','clear'},(i,cuts.keys())
    rows=[]
    for stage,(image,addr,data) in cuts.items():
        n=(r.get(100)%64)+1 if stage=='target' else 32
        torn=interrupted(image,addr,data,n)
        x=Pair(i,cold=True,journal=True,restart=torn)
        x.frequency_khz=14050
        x.advance(450,stimulus=Supply(i))
        assert outside(x.m.ee)==outside(r.base) and x.get(139)==2 and not x.m.report()['fault'],(i,stage,x.get(139),x.m.report())
        rows.append([i,catalog()[i]['name'],stage,hex(addr),n,'restored',x.get(139)])
    return rows


def reset(job):
    i,side,case=job
    r=Pair(i,cold=True,journal=True)
    q=Probe(i,82.8145+27.4115j)
    r.frequency_khz=14050
    r.advance(350,stimulus=q)
    if case=='switch':
        r.key(13)
        r.advance(430,stimulus=q)
        r.p.port[5]=0
        r.advance(14,stimulus=q)
        assert r.contacts()==1,(i,side,r.contacts())
    else:
        r.key(9)
        r.advance(40,stimulus=q)
        assert q.on
    r.reset_cpu(side,independent=True)
    if side==1:
        # The probe latch loses its drive on reset.
        r.m.lines.setdefault(0,0)
    off=None
    for k in range(200):
        r.advance(1,stimulus=q)
        if not q.on and off is None: off=(k+1)/2
        assert r.m.lines[5]&2 and r.p.lines[1]&49152==49152,(i,side,case,k)
    assert not q.on and not r.m.changes and bytes(r.m.ee)==r.base
    if case=='switch': assert r.contacts()==1,(i,side,r.contacts())
    return [i,catalog()[i]['name'],case,side,off,r.contacts(),r.m.report()['fault'],r.p.report()['fault']]


if __name__=='__main__':
    reset_mode='--reset' in sys.argv
    with ProcessPoolExecutor(3) as pool,open(sys.argv[1],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        if reset_mode:
            w.writerow('profile build case cpu probe_off_ms final_contacts fault1 fault2'.split())
            for row in pool.map(reset,[(i,s,k) for i in range(37) for s in (1,2) for k in ('tune','switch')]):
                w.writerow(row)
                f.flush()
        else:
            w.writerow('profile build stage page prefix result recovery'.split())
            for rows in pool.map(trial,range(37)):
                w.writerows(rows)
                f.flush()

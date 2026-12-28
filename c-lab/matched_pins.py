"""Matched PTT and RA14 stimuli, no physical interfaces."""
from pathlib import Path
import csv, sys
from concurrent.futures import ProcessPoolExecutor
from core_matrix import jobs
from rx28 import configured
from autonomous import Pair


def state(r):
    m,p=r.m,r.p
    return (m.lines.get(5,0)>>1&1, m.lines.get(6,0)&3,
            p.lines.get(1,0)>>14&3, p.lines.get(5,0)&1)


def detail(r):
    m,p=r.m,r.p
    return (*state(r),m.lines.get(3,0)>>6&1,
            *(f"{m.i2c.word(a):04x}" for a in (32,33,34)),
            m.port[0]>>14&1, m.adc[0],m.adc[2],m.adc[4],p.adc[1])


def sample(r, stock, rf):
    trace=[]
    def frames():
        return len(r.trace) if stock else r.wire.stats["frames"]
    for phase,steps in [('ready',2),('ptt1',200),('drive_trip',80),('clear',120)]:
        if stock:
            r.setptt(int(phase in ('ptt1','drive_trip')))
            if phase=='drive_trip':
                r.board.faults.add('Drive trip')
            else:
                r.board.faults.discard('Drive trip')
        else:
            r.p.port[5]=0 if phase in ('ptt1','drive_trip') else 4096
            r.m.port[0]=(r.m.port[0]|0x4000)^(0x4000 if phase=='drive_trip' else 0)
        prior=None
        initial=frames()
        if rf:
            r.m.adc[:5]=[180,8,180,8,100] if phase=='drive_trip' else [0]*5
        for j in range(steps):
            r.step()
            assert bool(r.m.port[0]&0x4000)==(phase!="drive_trip"), (phase,r.m.port[0])
            current=detail(r)
            if current!=prior or j+1==steps:
                trace.append([phase,(j+1)/2,frames()-initial,*current])
                prior=current
    return trace,rf


def original(task):
    job,rf=task
    i,name=job[:2]
    r=configured(job,cat=False,tuner=True)
    r.m.adc[5]=r.p.adc[0]=r.p.adc[8]=75
    r.p.adc[1:3]=[500,512 if name.endswith(('pk4','pk5')) else 0]
    with r.cores(False):
        r.advance(2800)
        if 'CAT NONE' in ' '.join(r.m.screen()):
            r.advance(9000)
        r.press(13)
        r.advance(r.time+800)
        return [i,name,"original"],sample(r,True,rf)


def replacement(task):
    job,rf=task
    i,name=job[:2]
    r=Pair(i)
    r.advance(320)
    r.key(13)
    r.advance(30)
    v=((300,350,480),(360,441,503),(320,380,480))[min(2,r.family-1)][r.get(960)-1]
    r.p.adc[1]=round(v/0.782)
    r.advance(200)
    assert r.get(110)==2
    result=sample(r,False,rf)
    assert r.m.report()['fault']&8 and r.m.lines[5]&2
    return [i,name,"AUTO"],result


if __name__=="__main__":
    if sys.argv[3] not in ("original","auto"):
        raise ValueError(sys.argv[3])
    with ProcessPoolExecutor(6) as pool, open(sys.argv[2],"w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("profile build mode stimulus phase ms frames rf1 rg01 rb1415 rf0 rd6 exp20 exp21 exp22 ra14 an0 an2 an4 peer_an1".split())
        tasks=((job,rf) for job in jobs(Path(sys.argv[1])) for rf in (False,True))
        for prefix,(trace,rf) in pool.map(original if sys.argv[3]=="original" else replacement,tasks):
            for row in trace:
                w.writerow([*prefix,"detectors" if rf else "pin",*row])
            f.flush()

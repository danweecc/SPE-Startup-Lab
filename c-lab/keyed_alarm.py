"""Measure digital outputs with virtual PTT held. No physical RF source."""
from autonomous import Pair


def trial(i):
    r=Pair(i,cold=True)
    r.advance(320)
    r.key(13)
    r.advance(30)
    level=r.get(960)
    assert level in (1,2,3)
    r.p.adc[1]=round(r.profile.decivolts[level-1]/.782)
    r.advance(200)
    r.p.port[5]=0
    r.advance(140)
    def active():
        assert r.contacts()==3 and not r.m.lines[5]&2 and r.p.lines[1]&49152==16384,(i,r.m.report(),r.p.report())
    active()
    r.p.port[0]|=32768
    r.advance(32)
    active()
    r.p.port[0]|=16384
    if r.family==1:
        source='RA14'
    else:
        r.advance(32)
        active()
        r.tach_mask=0
        source='tach'
    start=r.n
    events=r.trace(700)
    def delay(idx,x):
        return next((t-start)/2 for t,*values in events if values[idx]==x)
    mask=delay(2,3)
    rf1=delay(1,1)
    kin=delay(0,1)
    held=events[-1][1]
    r.p.port[5]=4096
    start=r.n
    events=r.trace(160)
    opened=delay(0,0)
    assert events[-1][1:]==(0,1,3) and r.p.report()['fault'] and r.m.report()['fault'],(i,events)
    assert mask<=kin and rf1<=kin and held==1 and not r.m.changes
    return [i,source,mask,rf1,kin,held,opened]

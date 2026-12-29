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
    # Each tuple contains time, commanded contacts, RF1 and inhibit mask.
    # The quiet gate now keeps BOTH transfer commands asserted while keyed.
    def delay(trace,idx,value):
        for t,*values in trace:
            if values[idx]==value:
                return (t-start)/2
        raise AssertionError((i,source,"missing transition",idx,value,trace))

    mask=delay(events,2,3)
    rf1=delay(events,1,1)
    assert 0<mask<=rf1 and all(e[1]==3 for e in events),(i,events)
    assert all(e[3]==3 for e in events if e[0]>=start+2*mask),(i,events)
    assert all(e[2:]==(1,3) for e in events if e[0]>=start+2*rf1),(i,events)
    held=events[-1][1]
    r.p.port[5]=4096
    start=r.n
    released=r.trace(160)
    assert [e[1:] for e in released]==[(3,1,3),(1,1,3),(0,1,3)],(i,released)
    kin=delay(released,0,1)
    opened=delay(released,0,0)
    assert kin>=30 and opened-kin>=14,(i,released)
    assert r.p.report()['fault'] and r.m.report()['fault'] and not r.m.changes,(i,released)
    return [i,source,mask,rf1,kin,held,opened]

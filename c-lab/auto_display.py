"""Exercise the AUTO foreground LCD pump through a virtual PMP controller."""
from autonomous import Pair


def trial(i):
    r=Pair(i,graphics=True,dark=bool(i%2),cold=True)
    bus=r.m.panel_bus
    for k in range(2600):
        r.advance(1)
        if bus.flips and r.get(253): break
    initial=bus.bitmap()
    assert r.get(253) and any(initial) and not all(v==255 for v in initial),(i,k,r.get(252))
    first=bus.flips
    r.frequency_khz=14050
    for j in range(2600):
        r.advance(1)
        if bus.flips>first and r.get(1)==14050 and bus.bitmap()!=initial: break
    assert bus.flips>first and bus.bitmap()!=initial and r.get(1)==14050,(i,k,j)
    assert not bus.visits and not bus.overrun and not r.m.report()['fault']
    assert not r.m.changes and not r.contacts() and r.m.lines[5]&2
    assert bytes(r.m.u.mem_read(0x6640,64))==bytes([165])*64
    return [i,int(i%2),(k+1)/2,(j+1)/2,bus.flips,bus.overrun,bus.visits,r.get(134)]

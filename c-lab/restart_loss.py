"""Drop actual full duplex SPI frames after an independent CPU2 reset."""
from autonomous import Pair
from auto_probe import Probe


def trial(i,kind='notice'):
    r=Pair(i,cold=True,journal=True,seeds=(111,222))
    r.frequency_khz=14050
    q=Probe(i,82.8145+27.4115j)
    r.advance(350,stimulus=q)
    r.key(9)
    r.advance(290,stimulus=q)
    assert r.get(109) and not r.m.changes
    r.reset_cpu(2,independent=True)
    wire=r.wire
    send=wire.advance
    seen=[0,0]
    def drop(ticks,stuck=False):
        if not stuck and wire.remaining and wire.remaining<=ticks:
            for n,(value,target) in enumerate(zip(wire.frame,((57<<26)|0x524553,(56<<26)|0x41434b))):
                if value==target:
                    seen[n]+=1
                    if (kind=='notice' and n==0 and seen[n]<=2 or
                        kind=='ack' and n==1 and seen[n]==1 or
                        kind=='all' and n==0):
                        wire.drop_next=True
        send(ticks,stuck)
    wire.advance=drop
    last=fault=None
    for k in range(240):
        r.advance(1,stimulus=q)
        if q.on: last=(k+1)/2
        if fault is None and r.m.report()['fault']: fault=(k+1)/2
        assert not r.contacts() and r.m.lines[5]&2 and r.p.lines[1]&49152==49152
    result=[i,kind,*seen,wire.stats['lost'],last or 0,fault,r.m.report()['fault'],r.p.report()['fault']]
    assert wire.stats['lost'] and fault and fault<=40 and not q.on and not r.get(109),result
    assert not r.m.changes and bytes(r.m.ee)==r.base,result
    return result

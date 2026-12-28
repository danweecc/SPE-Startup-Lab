"""Exercise two independent AUTO Full sessions, including persisted menu writes."""
from tempfile import TemporaryDirectory
from compare_panel import Session
from power_cuts import outside
from radio_frames import frame


def trial(i):
    with TemporaryDirectory() as path:
        def open_panel():
            return Session('AUTO Full',i,workspace=path,dark=bool(i%2))
        s=open_panel()
        r=s.r
        initial=bytearray(r.m.ee)
        def step(n):
            for _ in range(n): s.step()
        for k in [17,17,16,17,17]:
            s.key(k)
            step(32)
        step(650)
        initial[1]^=2
        assert r.get(132)==1 and outside(initial)==outside(r.m.ee),(i,r.get(132))
        assert r.m.panel_bus.flips and not r.m.panel_bus.overrun and r.get(252)!=10
        data=bytes(r.m.ee)
        s.close()
        s=open_panel()
        r=s.r
        assert bytes(r.m.ee)==data and not r.m.changes
        r.frequency_khz=0
        bus=r.m.panel_bus
        for j in range(18):
            r.p.rx[1].extend(frame(dict(radio="ICOM",model_code=""),14050))
            step(40)
        assert r.get(35)==14050 and bus.flips and not r.m.report()['fault']
        s.key(0xa3)
        step(620)
        assert r.get(135) and bytes(r.m.tx[1]).find(b'SP')>=0
        before=bus.flips
        old=bus.bitmap()
        seq=r.get(135)
        submitted=r.get(134)>>1
        # Exercise the meter inputs independently of the ATU probe source.
        def meter(pair,us):
            s.probe(pair,us)
            pair.m.adc[5]=113
            pair.m.adc[:4]=[40,2,40,2]
        for j in range(30):
            r.p.rx[1].extend(frame(dict(radio="ICOM",model_code=""),14050))
            r.advance(40,stimulus=meter)
            if (r.get(253)>>1)>submitted and bus.bitmap()!=old: break
        else: raise AssertionError((i,submitted,r.get(253),r.get(135),r.m.report()))
        assert not r.m.report()['fault'] and bus.flips>before,(i,r.m.report(),before,bus.flips)
        r.m.port[0]&=~0x4000
        for t in range(40):
            r.advance(1,stimulus=meter)
            if r.m.report()['fault']: break
        assert r.m.report()['fault'] and r.m.lines[5]&2 and not r.contacts()
        step(120)
        assert r.get(135)>seq
        assert not bus.overrun and r.get(252)!=10 and not r.m.changes
        s.close()
        return [i,int(i%2),len(data),r.get(35),20*(j+1),.5*(t+1),bus.flips,bus.overrun,r.get(135)-seq]

def tune(i):
    with TemporaryDirectory() as path:
        def start():
            s=Session('AUTO Full',i,workspace=path,dark=bool(i%2))
            s.probe.assign(1,82.8145+27.4115j)
            s.inputs(0,14050,0)
            for _ in range(420): s.step()
            return s
        s=start()
        r=s.r
        s.key(9)
        for n in range(5000):
            s.step()
            if r.get(132) or r.m.report()['fault']: break
        assert r.get(132)==1 and not s.probe.overlap and not r.m.panel_bus.overrun,(i,n,r.m.report(),s.probe.pulses)
        saved=bytes(r.m.ee)
        network=s.probe.relays.network
        s.close()
        other=start()
        assert bytes(other.r.m.ee)==saved and not other.r.m.changes
        assert other.probe.relays.network==network and not other.r.m.report()['fault']
        other.close()
        return [i,(n+1)/2,s.probe.pulses,*network,s.probe.overlap,r.m.panel_bus.overrun]

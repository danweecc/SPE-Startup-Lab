"""Offline AUTO pulse fixture. Only latch, expander and analog connections."""
from types import SimpleNamespace
from relay_bank import Contacts, Timing
from plant import counts, gamma, network, swr
from detector import Detector
from antenna_detector import stimulus
from rf_network import Network
from pin_supply import Supply
from autonomous import Pair, catalog


class Probe:
    def __init__(self,i,load,noisy=False,*,dynamic=False):
        from auto_board import board
        from auto_envelope import Envelope
        self.envelope=Envelope(board(i),sigma=.55 if noisy else 0) if dynamic else None
        self.family=board(i).detector
        self.detector=Detector(701) if noisy else None
        self.model=Network() if noisy else network
        self.tail=0
        self.supply=Supply(i)
        self.load=load
        self.relays=Contacts(Timing(5,3,1))
        self.filters=SimpleNamespace(coil=0)
        self.pulses=self.overlap=0
        self.on=False
        self.watts=5
        self.stock_bridge=False
        self.normalize_bridge=False
        self.bridge_response=None
        self.source=None

    def __call__(self,r,us):
        self.supply(r,us)
        self.relays.update(us/1000,r.m.i2c,self.filters)
        request=bool(r.m.lines.get(0,0)&8192)
        if request:
            self.pulses+=int(not self.on)
            self.overlap+=bool(self.relays.pending)
            assert r.m.lines[5]&2 and not r.contacts() and r.p.lines[1]&49152==49152
        if self.source is not None:
            self.watts=self.source(request,self.on,r.m.adc)
        self.on=request
        l,c,h=self.relays.network
        w=self.watts if request else 0
        seen=self.model(getattr(self,"network_khz",r.frequency_khz),self.load,l,c if h is not None else 0,h or 0)
        if self.envelope:
            samples,_=self.envelope.step(r.delta/36000,w,gamma(seen),gamma(self.load),0,0,
                                         False,1 if r.m.ee[r.profile.identity_address]==61 else 2)
            r.m.adc[:4]=samples[:4]
            return
        f,_=counts(self.load,w)
        pair=counts(seen,w)
        if self.detector and (w or self.tail):
            self.tail=10 if w else self.tail-1
            pair=self.detector.sample(w,gamma(seen),0.5)
        series=1 if r.m.ee[156]==61 else 2
        corrected=0
        if self.stock_bridge and w:
            from power_pickoff import sample
            from web_rf import pa_forward_gain
            f=sample(r.profile.name,w,False)[0]
            corrected=f*pa_forward_gain(r.profile.name,False,series)//100
            pair=(f,min(1023,round(corrected*gamma(seen))))
        bridge=stimulus(self.family,series,False,f,gamma(self.load),pair[0]) if w else (0,0)
        # The internal pulse has no external transceiver. Filter the shared
        # PA pickoff after generating the independent antenna channels.
        d = self.bridge_response
        if d is not None and (w or d.f > .01 or d.r > .01):
            pair=d.envelopes(f,corrected*gamma(seen),r.delta/36000)
        if self.stock_bridge and self.normalize_bridge and w:
            # Offline fixed 5 W sensitivity test only. Convert measured codes,
            # never the model impedance, into the original AUTO count domain.
            base=sample(r.profile.name,5,False)[0]
            ref=counts(self.load,5)[0]
            reverse_ref=base*pa_forward_gain(r.profile.name,False,series)//100
            pair=(round(pair[0]*ref/base),round(pair[1]*ref/reverse_ref))
            bridge=tuple(round(x*ref/base) for x in bridge)
        r.m.adc[:4]=[*pair,*bridge]


def trial(i,noisy=False):
    load=82.8145+27.4115j
    r=Pair(i,journal=True)
    r.frequency_khz=14050
    q=Probe(i,load,noisy)
    r.advance(400,stimulus=q)
    cuts={}
    service=r.m.storage.service
    def capture(c):
        pending=c.storage.pending
        service(c)
        if pending and not c.storage.pending:
            _,a,data=pending
            if a==0xc040 and data!=bytes([255])*64:
                cuts['armed']=bytes(c.ee)
            if a>=65536:
                cuts['target']=bytes(c.ee)
    r.m.storage.service=capture
    r.key(9)
    for k in range(5000):
        r.advance(1,stimulus=q)
        if r.get(132) or r.m.report()['fault']:
            break
    a=r.get(100)
    l,c,h=q.relays.network
    assert r.get(132)==1 and r.get(72)==2 and not q.overlap and not q.on,(i,k,r.m.report(),r.get(137),a,cuts.keys(),q.pulses)
    expected=bytearray(r.base)
    expected[a:a+3]=bytes([l,c&255,(c>>8)|(h<<6)])
    def protected(e):
        return e[:0xc000]+e[0xe900:]
    assert protected(expected)==protected(r.m.ee) and len(cuts)==2,(i,a,q.relays.network,r.m.ee[a:a+3],cuts.keys())
    final=swr(q.model(14050,load,l,c,h))
    assert final<1.2
    for name,image in list(cuts.items())+[('committed',bytes(r.m.ee))]:
        x=Pair(i,journal=True,restart=image)
        x.frequency_khz=14050
        plant=Probe(i,load,noisy)
        x.advance(400,stimulus=plant)
        ok=name=='committed'
        assert x.get(139)==2 and not x.m.report()['fault'] and protected(x.m.ee)==protected(expected if ok else r.base)
        if ok:
            assert plant.relays.network==(l,c,h),(i,plant.relays.network,(l,c,h))
            x.key(9)
            x.advance(230,stimulus=plant)
            assert x.get(72)==3 and not x.get(132) and not x.m.changes,(i,x.m.report(),x.get(72))
    return [i,catalog()[i]['name'],hex(a),k/2,q.pulses,q.overlap,l,c,h,round(swr(load),4),round(final,4),len(cuts),1]


if __name__=='__main__':
    import csv,sys
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(7) as pool,open(sys.argv[1],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('profile build address commit_ms pulses overlap L C side bare_swr final_swr recovered no_rewrite'.split())
        for row in pool.map(trial,range(37),['--noisy' in sys.argv]*37):
            print(*row,flush=True)
            w.writerow(row)

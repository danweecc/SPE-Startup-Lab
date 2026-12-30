"""Independent, pre-approved simulator image slots and disposable virtual flash."""
from dataclasses import dataclass
from web_builds import folder,selected,versions
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace
import base64
import sys

from flash import PAGE, PF, Pair as FlashPair, profile, stock_catalog as catalog
from plant import counts, network, swr

CROOT=Path(__file__).resolve().parent/'c-lab'
sys.path[1:1]=[str(CROOT),str(CROOT/'.tools')]
GUESTS={1:('1graphic','1auto'),2:('2auto',)}
MATRIX=((1,2,3,4,0),(5,6,7,8,9),(10,0,11,12,13),(14,15,16,0,17))
FAULTS=('Drive trip','SWR trip','AL high','RD9 low')

@dataclass(frozen=True)
class Slot:
    side:int
    name:str
    image:bytes
    stock:object=None
    version:str="current"

    def summary(self):
        return dict(version=self.version,side=self.side,name=self.name,sha=sha256(self.image).hexdigest(),
                    pages=len(self.image)//PAGE,auto=self.stock is None)


def guest(side,variant,raw=None,version='current'):
    if variant not in GUESTS[side]:raise ValueError("Wrong processor or replacement variant")
    path=folder(version)/('cpu'+variant+'.elf')
    if not path.is_file():raise ValueError("Build the approved AUTO image on this host first")
    # Untrusted uploads are never passed to the ELF parser.
    try:
        from build import readback
        with selected({side:Slot(side,path.name,b"",version=version)}):image=readback(variant)
    except ImportError as e:
        raise ValueError("Install c-lab dependencies first") from e
    if raw is not None and raw!=path.read_bytes() and raw!=image:
        raise ValueError("Replacement must match the host build for this CPU")
    return Slot(side,path.name,image,version=version)


def uploaded(side,raw,name):
    info=profile(raw,name)
    if info:
        return Slot(side,info['name'],FlashPair().install(raw)[side-1],info)
    for version in versions():
        for variant in GUESTS[side]:
            try:return guest(side,variant,raw,version)
            except ValueError:pass
    for info in catalog():
        if sha256(raw).hexdigest()==info['images'][side-1]['sha']:
            return Slot(side,info['name'],raw,info)
    raise ValueError("Unknown image or wrong CPU. Use a catalogued package, raw stock half or matching local AUTO build.")


def program(slots,previous,cut,*,on_cut=None):
    """Page operations on a scratch pair. Do not activate a partial install."""
    if set(slots)!={1,2}:raise ValueError("Choose both processors")
    a,b=slots[1],slots[2]
    if a.stock and b.stock and a.name[-1]!=b.name[-1]:raise ValueError("Stock halves must use the same model")
    targets=(a.image,b.image)
    pair=FlashPair(previous)
    # Retain an unchanged peer on a single-processor update. Re-selecting
    # both current images explicitly requests a full reinstall.
    sides=[i for i in (1,0) if previous[i] is None or previous[i][:len(targets[i])]!=targets[i]] or [1,0]
    total=sum(len(targets[i])//PAGE for i in sides)
    if not 0<=cut<=total:raise ValueError("Cut page exceeds total page count")
    count=0
    for i in sides:
        t=targets[i]
        chip=pair.chips[i]
        for off in range(0,len(t),PAGE):
            count+=1
            chip.erase(PF+off)
            if count==cut:
                if on_cut:on_cut(pair,targets,slots)
                return dict(complete=False,page=count,total=total,side=i+1,offset=hex(off),
                    erased=chip.pf[off:off+PAGE]==bytes([255])*PAGE,
                    verified=count-1,boot=all(sha256(c.boot).hexdigest()==c.seal for c in pair.chips))
            chip.write(PF+off,t[off:off+PAGE])
            if chip.pf[off:off+PAGE]!=t[off:off+PAGE]:raise ValueError("Virtual flash verify failed")
    pair.verify(targets)
    return dict(complete=True,verified=total,total=total,boot=True,programmed=[i+1 for i in sides])


class AutoRig:
    """Adapt the replacement firmware bench to the stock browser controls."""
    def __init__(self,job,graphics,ee,pickup=False):
        self.pickup=None
        if pickup:
            from web_pickup import Pickup
            self.pickup=Pickup()
        from autonomous import Pair
        from auto_probe import Probe
        from plant import Plant,Drive
        from connectors import Connectors
        from auto_speed import web_pair
        # Approved CPU1 images declare the probe interface in descriptor word 4.
        # Older builds still require the original ideal pulse source.
        raw=bool(int.from_bytes(job[2][0x1f10:0x1f14],"little") & 512)
        token=web_pair.set(True)
        try:
            self.g=Pair(job[0],graphics=graphics,journal=True,restart=ee,images=job[2:],raw_bridge=raw,rf_pickup=pickup,independent_rf=pickup)
        finally:
            web_pair.reset(token)
        self.m,self.p=self.g.m,self.g.p
        self.graphics=graphics
        self.probe=Probe(job[0],50+0j)
        if raw:
            from relay_bank import Contacts
            self.probe.relays=Contacts()
            self.probe.stock_bridge=True
        self.trace=dict(points=[],count=0,best=None)
        self.tracking=False
        from thermal_rig import Cooling
        self.cooler=Cooling()
        self.plant=q=Plant()
        q.drive=Drive(1,7140,5,12)
        q.loads.route=(1,0,1)
        q.loads.valid=True
        self.board=SimpleNamespace(live=True,faults=set(),remote=False,amps=None,vout=0,alc=None)
        self.io=Connectors(self)
        from comparators import Comparators
        self.board.comparators=Comparators(sense_swr=False)
        self.board.trip=set()
        self.ptt=0
        self.release=0
        self.images=self.g.images
        self.keys=range(1,18)
        self.m.key=None

    @property
    def time(self):return self.g.n/2

    @property
    def n(self):return self.g.wire.stats['frames']

    def setptt(self,v):
        self.ptt=v
        for port,bit,mask in ((5,4096,1),(3,16384,2)):
            self.p.port[port]=(self.p.port.get(port,0)&~bit)|(0 if v&mask else bit)

    def press(self,k,hold=None):
        self.m.key=k
        self.m.panel_contacts=[(j,row.index(k)) for j,row in enumerate(MATRIX) if k in row]
        self.release=self.time+(hold or 20)

    def reset_cpu(self,i):
        from auto_speed import web_pair
        token=web_pair.set(True)
        try:
            self.g.reset_cpu(i+1,independent=True)
        finally:
            web_pair.reset(token)
        self.m,self.p=self.g.m,self.g.p
        self.m.key=None
        self.m.panel_contacts=()
        self.setptt(self.ptt)

    def step(self):
        if self.m.key and self.time>=self.release:
            self.m.panel_contacts=()
            self.m.key=None
        q=self.plant
        d=q.drive
        if not self.pickup:self.g.frequency_khz=d.khz
        port=1+(self.g.get(41)&1)
        mask=self.m.i2c.word(32)>>10
        ant=mask.bit_length() if mask and not mask&(mask-1) else 1
        q.loads.route=(port,0,ant)
        try:
            q.load=q.loads.profiles[ant].impedance(d.khz)
            q.loads.valid=True
        except (ValueError,KeyError):
            q.loads.valid=False
            q.load=50+0j
        self.probe.load=q.load
        self.probe.watts=d.power if q.loads.valid else 0
        detector=self.board.comparators
        front=getattr(self.board,"front",None)
        if front and (self.pickup or d.enabled or front.actual or front.peak or front.cap):
            operate=bool(self.g.get(960)) and self.g.get(110)!=4
            request=d.power if d.enabled and self.ptt==port==d.port else 0
            if self.pickup:
                request=self.pickup.step(self,port)
            if q.ramp_drive and operate and not self.probe.on and not (self.pickup and self.pickup.start is not None):
                request=front.ramp(request,self.p.adc[2],self.g.family in (4,5))
            else:
                front.ramp_w=0.
            pickup_ok=not self.pickup or not self.pickup.settings["shared_loss"]
            front.sample(.5,request,d.port,self.m,operate,pickup_ok=pickup_ok)
            if self.pickup:self.pickup.sample(self)
            self.board.trip=front.protect(.5,operate,detector,pickup_ok=pickup_ok)
        for name,chip,portno,bit,high in [('Drive trip',self.m,0,14,False),('SWR trip',self.m,0,15,False),('AL high',self.p,0,14,True)]:
            active=name in self.board.faults or name in self.board.trip
            chip.port[portno]=(chip.port.get(portno,0)&~(1<<bit))|((active==high)<<bit)
        self.g.advance(1,stimulus=self.stimulus)
        if self.pickup:self.pickup.observe(self)
        self.board.vout=self.probe.supply.voltage/10

    def stimulus(self,g,us):
        q=self.plant
        was_on=self.probe.on
        self.probe.network_khz=q.drive.khz
        self.probe(g,us)
        l,c,h=self.probe.relays.network
        q.z=network(q.drive.khz,q.load,l,c if h is not None else 0,h or 0)
        # Catch short RF pulses between browser polls. Report the settled
        # simulated network, independent of the firmware's ADC estimate.
        if self.probe.on and not was_on:
            if not self.tracking:
                self.trace=dict(points=[],count=0,best=None)
            trace=self.trace
            trace['count']+=1
            ratio=round(swr(q.z),3) if q.z.real>0 else None
            point=[trace['count'],l,c,h,ratio]
            trace['points'].append(point)
            del trace['points'][:-256]
            if ratio is not None and (trace['best'] is None or ratio<trace['best'][4]):
                trace['best']=point
        self.tracking=bool(self.probe.on or g.get(109))
        d=q.drive
        drive=d.power if d.enabled and self.ptt==d.port==q.loads.route[0] and q.loads.valid else 0
        if self.pickup:
            drive=self.pickup.actual
        amplified=g.contacts()==3 and not self.m.lines.get(5,2)&2
        front=getattr(self.board,"front",None)
        if self.probe.on:
            q.forward=self.probe.watts
        elif front and drive:
            q.forward=front.output(self.board.gain_db,g.get(118)) if amplified else front.actual
        else:
            q.forward=min(400,drive*(10**(d.gain/10) if amplified else 1))
        # K3 still points to the PA while bias is off. Do not mistake
        # incoming RF for bypass power on the output detector.
        if self.pickup and not self.probe.on and not amplified and g.contacts():
            q.forward=0
        if self.board.comparators.inhibit:
            q.forward=0
        if front and not self.probe.on and (drive or front.held):
            from math import sqrt
            from plant import gamma
            front.detectors(self.m,sqrt(512*q.forward),gamma(q.z),gamma(q.load),.5)
            if front.held<.49:front.held=0
        elif drive and not self.probe.on:
            self.m.adc[:4]=[*counts(q.z,q.forward),*counts(q.load,q.forward)]
        if not front:self.m.adc[4]=min(1023,round(20*drive))
        q.state='Input overdrive' if self.board.comparators.inhibit else 'AUTO tune pulse'  if self.probe.on else 'RF muted' if not drive else 'Amplified' if amplified else 'Input drive'
        voltage=self.probe.supply.voltage/10
        self.board.amps=q.forward/(.55*voltage) if amplified and voltage>1 and not self.probe.on else 0.
        loss=q.forward*(1/.55-1) if amplified else 0.
        if q.variable_pa and front and amplified and not self.probe.on:
            self.board.amps,loss=front.consumption(q.forward,voltage)
        centered=g.family in (4,5)
        self.p.adc[2]=min(1023,(512 if centered else 0)+round(self.board.amps*10/(.8695 if centered else .8064)))
        self.cooler.spin(g,us)
        q.cooling=sum(self.cooler.rpm)/12000
        q.heat(g.delta/36e6,loss,q.cooling)
        self.m.adc[5]=self.p.adc[0]=min(1023,round(q.temp/.322))


def image_snapshot(r,graphics):
    if graphics:
        bitmap=r.m.panel_bus.bitmap()
        return bytes((x>>i)&1 for x in bitmap for i in range(7,-1,-1))
    from lab import picture
    raw=picture(r.m).split(b'\n',3)[3]
    return bytes(int(v<128) for v in raw[::3])


def instrumentation(r):
    auto=isinstance(r,AutoRig)
    mixed=hasattr(r,"replacement")
    fans=r.cooler if auto else getattr(r.plant,'fans',None)
    return dict(mixed=r.summary() if mixed else None,volts=round(r.board.vout,2),amps=None if r.board.amps is None else round(r.board.amps,3),
                alc=None if r.board.alc is None else round(r.board.alc,3),
                supply="RX monitor" if mixed else "AUTO selector" if auto else "PA model" if r.board.pa_model else "Fixed source",
                pins=[int(bool(r.m.lines.get(3,0)&64)),r.m.i2c.word(33)>>7&1,r.p.lines.get(5,0)&1,r.m.lines.get(0,0)>>7&1],
                bias=bool(r.m.lines.get(5,0)&2),pots=r.m.pots,fan=[round(v) for v in fans.rpm] if fans else [],
                faults=sorted(r.board.faults),words=[hex(r.m.i2c.word(a)) for a in (32,33,34)],
                lines=r.io.level[:6],remote=r.board.remote,peer=r.p.adc[:6],
                error=[c.report()['fault'] for c in (r.m,r.p)] if auto else [],
                serial=[bytes(chip.tx[ch][-48:]).hex(' ') for chip,ch in ((r.m,1),(r.p,1),(r.p,0),(r.m,0))])

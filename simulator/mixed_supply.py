"""Virtual PA instrumentation only. No output path to RF1 or radio release."""
from dataclasses import dataclass,asdict,fields
from math import exp
from supply_logic import PeerRequest

@dataclass(frozen=True)
class Mode:
    input:int
    route:int
    power:int
    operate:int
    alternate:int
    band1:int
    band2:int
    temperature:int
    flag24:int
    selector:int
    @classmethod
    def decode(cls,payload):
        if not 0<=payload<1<<26:raise ValueError("Expected type 23 payload")
        return cls(*(payload>>shift&mask for shift,mask in (
            (0,1),(1,7),(4,3),(6,1),(7,1),(8,15),(12,15),(16,255),(24,1),(25,1))))

@dataclass(frozen=True)
class Evidence:
    fresh:bool=False
    single_ptt:bool=False
    selected:bool=False
    bands_agree:bool=False
    counter_clear:bool=False
    detectors_clear:bool=False
    rail_stable:bool=False
    contacts_settled:bool=False
    protections_clear:bool=False
    inhibit_confirmed:bool=False
    def missing(self):
        return [f.name for f in fields(self) if getattr(self,f.name) is not True]

class SupplyProbe:
    """Isolated, zero-load bench with an independent simulated rail source."""
    def __init__(self,name):
        from pa_supply import profiles
        self.name=name
        self.two=name.endswith('pk1')
        self.volts=(36.,44.1,50.3) if name.endswith('pk2') else next(
            row['volts'] for row in profiles().values() if name in row['files'])
        self.peer=PeerRequest(name)
        self.rail=self.target=self.settled=0.
        self.alarm=self.premature=False
        self.request=None
        self.sample=None
        self.changed=0
        self.last=None
        self.last_mode=self.last_health=self.last_adc=-10000
        self.feedback=None
        self.reason=[]
    def receive(self,time,source,word):
        t,x=word>>26,word&0x3ffffff
        if source==1 and t==35:
            self.sample=Mode.decode(x)
            self.last_mode=time
        if source==2 and t==7:self.last_health=time
        if source==2 and t==2:
            self.last_adc=time
            self.feedback=(x&1023)*.0782

    def tick(self,r):
        # A bench request never replaces a word on the SPI wire.
        mode=self.request or self.sample
        if mode is None:return
        now=r.time
        fresh=all(now-t<300 for t in (self.last_mode,self.last_health,self.last_adc))
        rf0,rg=self.peer.update(mode.operate+2*mode.alternate,mode.power,mode.temperature,r.ptt,.5)
        enabled=fresh and mode.power<3 and rf0==int(self.two) and not self.alarm
        target=self.volts[mode.power] if enabled else 0.
        if target!=self.target:self.settled=0.
        self.target=target
        self.rail+=(target-self.rail)*(1-exp(-.5/(60 if target>self.rail else 500)))
        r.p.adc[1]=min(1023,round(self.rail/.0782))
        r.board.vout=self.rail
        close=enabled and self.feedback is not None and max(abs(self.feedback-target),abs(self.rail-target))<.05*target
        self.settled=self.settled+.5 if close else 0.
        if not r.ptt:self.premature=False
        elif self.settled<50:self.premature=True
        relays=tuple(r.m.i2c.word(i) for i in (32,33,34))
        if relays!=self.last:self.last,self.changed=relays,now
        # No physical contact or exciter acknowledgement exists on this link.
        # Record unmet conditions without feeding any decision to the guests.
        self.reason=Evidence(fresh,r.ptt in (1,2),r.ptt==1+mode.input,
            self.sample is not None and self.sample==mode and mode.operate==1 and mode.route in range(1,7)
            and (mode.band1,mode.band2)[mode.input]==self.counter_band,
            self.counter_quiet,not r.plant.drive.enabled and all(r.m.adc[j]==0 for j in (0,2,4)),
            self.settled>=50 and not self.premature,now-self.changed>=30 and self.contact_feedback,
            not self.alarm and not r.board.faults and (r.m.port[0]&0xc000)==0xc000
            and not (r.m,r.p)[r.replacement-1].c.get(0x108),False).missing()
    counter_band=None
    counter_quiet=False
    contact_feedback=False
    def snapshot(self):
        return dict(target=self.target,volts=round(self.rail,2),feedback=self.feedback,
                    stable=self.settled,early=self.premature,blocked=self.reason or ['missing telemetry'],
                    mode=asdict(self.sample) if self.sample else None)

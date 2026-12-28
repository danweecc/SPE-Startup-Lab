"""Optional AUTO analog experiment. Inputs in W, V, ms. No physical transport."""
from math import isfinite,exp,sqrt
from analog_rf import adc,Peak
from antenna_detector import stimulus
from detector import Detector


class Envelope:
    """Independent detector dynamics before board-specific compensation."""
    def __init__(self,profile,seed=701,sigma=0,efficiency=.6):
        if not 0<efficiency<=1: raise ValueError('Invalid efficiency')
        self.pa=Detector(seed,sigma=sigma,ripple=0)
        self.ant=Detector(seed+1,sigma=sigma,ripple=0)
        self.peak=Peak()
        self.drive=Peak()
        self.amps=0.
        self.profile=profile
        self.efficiency=efficiency

    def step(self,dt,watts,pa,antenna,drive,volts,enabled,series):
        if (not all(map(isfinite,(dt,watts,pa,antenna,drive,volts))) or
            not 0<dt<=100 or min(watts,drive,volts)<0 or
            not 0<=pa<=1 or not 0<=antenna<=1 or series not in (1,2)):
            raise ValueError('Invalid detector stimulus')
        f,r=self.pa.sample(watts,pa,dt)
        a,b=self.ant.sample(watts,antenna,dt)
        # The ADC noise fixture must not synthesize a permanent RF source
        # after both physical envelopes have decayed below half an LSB.
        if not watts and max(self.pa.f,self.pa.r,self.ant.f,self.ant.r)<.5:
            f=r=a=b=0
        bridge=stimulus(self.profile.detector,series,enabled,a,min(1,b/a) if a else 0,f)
        # The 220 ms peak estimate is diagnostic only. The drive detector
        # has its own input and must not report probe power as exciter RF.
        self.peak.step(f,dt)
        vin=self.drive.step(1.5*sqrt(drive/50),dt)
        # Estimated DC draw and first-order response, no device fit.
        target=watts/(volts*self.efficiency) if enabled and volts>=1 else 0
        self.amps+=(target-self.amps)*(1-exp(-dt/2))
        return (f,r,*bridge,adc(vin)),adc(self.amps*.005*38.3/4.64)


def trial(i):
    from auto_probe import Probe
    from autonomous import Pair
    r=Pair(i,cold=True,journal=True)
    r.frequency_khz=14050
    e=Envelope(r.profile)
    series=1 if r.profile.identity==61 else 2
    cold,off=e.step(.5,0,0,0,0,0,False,series)
    assert not any(cold) and not off
    rise,_=e.step(.1,100,.1,.2,5,48,True,series)
    for _ in range(24):
        stable,amps=e.step(.5,100,.1,.2,5,48,True,series)
    changed,_=e.step(.5,100,.5,.6,5,48,True,series)
    tail,current=e.step(.5,0,0,0,0,0,False,series)
    assert 0<rise[0]<stable[0] and changed[1]>stable[1] and changed[3]>stable[3]
    assert 0<current<amps and 0<tail[0]<stable[0] and e.peak.volts>tail[0]
    q=Probe(i,82.8145+27.4115j,dynamic=True)
    r.advance(350,stimulus=q)
    r.key(9)
    for k in range(5000):
        r.advance(1,stimulus=q)
        if r.get(132) or r.m.report()['fault']:break
    result=[i,r.profile.detector,rise[0],stable[0],changed[3],tail[0],amps,current,
            q.pulses,q.overlap,(k+1)/2,r.get(132),r.m.report()['fault']]
    assert r.get(132)==1 and not q.on and not q.overlap and not r.m.report()['fault'],result
    return result

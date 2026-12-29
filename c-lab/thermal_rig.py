"""Optional replacement-pair plant. All speeds and time constants are illustrative."""
from math import expm1,isfinite
from lab import IO
from analog_rf import adc


def fan_duty(r,j,period):
    p=r.p
    oc2=r.profile.fan=='OC2' or (r.profile.fan=='dual' and j>=2)
    base=IO+0x3000+512*int(oc2)
    enabled=p.c.get(base)&32768 and p.c.get(IO+0xa00)&32768
    duty=min(1,p.c.get(base+32)/period) if enabled else 0
    return duty


class Cooling:
    def __init__(self):
        self.volts=[12.,-12.,5.]
        self.rpm=[0.]*4
        self.phase=[0.]*4
        self.stall=0
        self.heat=75.
        self.ambient=75.
        self.loss=0.  # added counts per second at zero cooling
        self.edges=[0]*4

    def __call__(self,r,us):
        p=r.p
        if r.family==1:
            plus,minus,five=self.volts
            if not all(map(isfinite,self.volts)): raise ValueError('Invalid virtual rails')
            p.adc[3:6]=[adc(plus*4.99/19.99),adc(-minus*4.99/19.99),adc(five*4.99/8.31)]
        dt=r.delta/36e6
        self.spin(r,us)
        flow=sum(self.rpm)/12000
        self.heat+=dt*(self.loss-(self.heat-self.ambient)*(.05+.4*flow))
        r.m.adc[5]=p.adc[0]=max(0,min(1023,round(self.heat)))

    def spin(self,r,us):
        r.tach_mask=0
        p=r.p
        dt=r.delta/36e6
        period=max(1,p.c.get(IO+0xa20))
        for j in range(4):
            duty=fan_duty(r,j,period)
            target=0 if self.stall&(1<<j) else 3000*duty
            self.rpm[j]+=(target-self.rpm[j])*(-expm1(-dt/.08))
            self.phase[j]+=dt*self.rpm[j]/30
            if self.phase[j]>=1:
                self.phase[j]%=1
                self.edges[j]+=1
                p.tach_edge(j,us/1000)

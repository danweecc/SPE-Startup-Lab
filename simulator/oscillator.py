"""Independent virtual PIC32 crystal domains. External time is in 36 MHz ticks."""
from dataclasses import dataclass
from math import isfinite

WALL=36_000_000
SCALE=1_000_000_000


@dataclass(frozen=True)
class PLL:
    crystal:int=8_000_000
    input_div:int=2
    multiply:int=18
    output_div:int=1
    start_us:int=2000
    lock_us:int=1000
    ppm:float=0
    phase:float=0
    ppm_per_c:float=0

    def __post_init__(self):
        if (self.input_div not in (1,2,3,4,5,6,10,12)
                or self.multiply not in (15,16,17,18,19,20,21,24)
                or self.output_div not in (1,2,4,8,16,32,64,256)
                or not 4e6<=self.crystal/self.input_div<=5e6
                or self.sys_hz>80e6 or not 0<=self.phase<1
                or any(type(x)!=int or x<0 for x in (self.start_us,self.lock_us,self.crystal))
                or not isfinite(self.ppm_per_c) or not abs(self.ppm)<=5000):
            raise ValueError('Invalid virtual oscillator or PLL')

    @property
    def sys_hz(self):
        return self.crystal*self.multiply/(self.input_div*self.output_div)


class Clock:
    def __init__(self,config):
        self.config=config
        self.temperature=25.
        self.offset=0.
        self.powered=True
        self.present=True
        self.age=self.wall=self.count=self.pb_ticks=0
        self.frac=int(config.phase*SCALE)
        self.pb_frac=0
        self.pb_div=2
        self.locks=0
        self.state='starting'

    @property
    def ppm(self):
        c=self.config
        value=c.ppm+self.offset+c.ppm_per_c*(self.temperature-25)
        if not abs(value)<=5000: raise ValueError('Clock error outside fixture range')
        return value

    @property
    def count_hz(self):
        return self.config.sys_hz*(1+self.ppm/1e6)/2

    @property
    def pb_hz(self):
        return self.count_hz*2/self.pb_div

    def until(self,cycles,*,peripheral=False):
        # Inverse of advance, rounded up to the next wall tick.
        if cycles<=0: raise ValueError('Expected a positive cycle count')
        rate=round(self.count_hz/WALL*SCALE)
        if peripheral:
            need=cycles*4*SCALE-self.pb_frac
            rate*=8//self.pb_div
        else:
            need=cycles*SCALE-self.frac
        return (need+rate-1)//rate

    def advance(self,ticks):
        if not isinstance(ticks,int) or ticks<0: raise ValueError('Expected nonnegative wall ticks')
        self.wall+=ticks
        if not self.powered:
            self.state='reset'
            self.age=0
            return 0,0
        if not self.present:
            self.age=0
            self.state='lost'
            return 0,0
        start=self.config.start_us*36
        ready=start+self.config.lock_us*36
        self.age+=ticks
        if self.age<ready:
            self.state='starting' if self.age<start else 'locking'
            return 0,0
        if self.state!='running': self.locks+=1
        self.state='running'
        live=min(ticks,self.age-ready)
        rate=round(self.count_hz/WALL*SCALE)
        n,self.frac=divmod(self.frac+live*rate,SCALE)
        # Retain fractional PBCLK cycles even across divider changes.
        pb,self.pb_frac=divmod(self.pb_frac+live*rate*(8//self.pb_div),4*SCALE)
        self.count+=n
        self.pb_ticks+=pb
        return n,pb


def domains(configs):
    if len(configs)!=2 or not all(isinstance(x,PLL) for x in configs):
        raise ValueError('Expected separate CPU1 and CPU2 PLL settings')
    return tuple(Clock(x) for x in configs)


def stock_step(r):
    if r._parallel is not None: raise ValueError('Independent clocks require sequential execution')
    for j,(c,clock) in enumerate(zip((r.m,r.p),r.clocks)):
        n,_=clock.advance(r.delta)
        if r.held_reset[j]:continue
        while n:
            until=(c.cp[11,0]-c.cp[9,0])&0xffffffff
            chunk=min(n,until or n)
            c.step(chunk)
            n-=chunk
        if clock.state=='running':
            clock.pb_div=1<<((c.c.get(0x1f80f000)>>19)&3)

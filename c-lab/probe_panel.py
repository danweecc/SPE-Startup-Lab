"""Replaceable RF loads and pulse observations for the offline comparison panel."""
from collections import deque
from math import isfinite
from auto_probe import Probe
from plant import swr
from sweep import Sweep


class PanelProbe(Probe):
    def __init__(self,index,*,dynamic=False):
        super().__init__(index,50+0j,True,dynamic=dynamic)
        self.loads={}
        self.history=deque(maxlen=40)
        self.antenna=1
        self.reason=''
        self.last=None

    def assign(self,number,source):
        if number not in range(1,7):
            raise ValueError('Choose ANT1 through ANT6')
        if isinstance(source,complex):
            if source.real<=0 or not isfinite(abs(source)):
                raise ValueError('Expected a finite passive impedance')
        else:
            source=Sweep(source)
        self.loads[number]=source

    def __call__(self,r,us):
        was=self.on
        # Resolve the load at the contacts, independently of guest intent.
        self.relays.update(us/1000,r.m.i2c,self.filters)
        self.antenna=self.relays.antenna
        source=self.loads.get(self.antenna,50+0j)
        self.reason=''
        try:
            if not self.antenna or not r.frequency_khz:
                raise ValueError('No stable antenna or frequency')
            self.load=source if isinstance(source,complex) else source.impedance(r.frequency_khz)
            self.watts=5
        except ValueError as e:
            self.reason=str(e)
            self.watts=0
        super().__call__(r,us)
        if self.on:
            l,c,h=self.relays.network
            z=self.model(r.frequency_khz,self.load,l,c if h is not None else 0,h or 0)
            self.last=(l,c,h,*r.m.adc[:4],swr(z))
        if was and not self.on and self.last:
            l,c,h,a,b,d,e,v=self.last
            self.history.append(f'{us/1000:8.1f} ms   {r.frequency_khz:5} kHz   L {l:3}   C {c:4}   '
                                f'{("OUT","IN")[h] if h is not None else "---":3}   '
                                f'{a:3}/{b:3}   {d:3}/{e:3}    {v:5.2f}')

    def display(self,r):
        l,c,h=self.relays.network
        label='open' if h is None else 'IN' if h else 'OUT'
        v=' / '.join(map(str,r.m.adc[:4]))
        return (f'ANT {self.antenna or "–"}   {self.reason or f"{self.load:.1f} Ω"}   L {l}   C {c} {label}   '
                f'AN0–3  {v}   Pulses {self.pulses}   Commits {r.get(132)}')

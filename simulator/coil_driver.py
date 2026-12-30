"""2K reference transfer relay drivers. Conditional estimates, not board timings."""
from dataclasses import dataclass
from math import exp, isfinite

from relay_bank import Contacts, Timing


@dataclass(frozen=True)
class Winding:
    # Illustrative fixed-armature model. The exhibit gives no winding L.
    ohm: float = 360
    henry: float = .36
    supply: float = 12
    pickup: float = .70
    dropout: float = .20
    capacitance: float = 10e-6
    beta: float = 100

    def __post_init__(self):
        if (not all(isfinite(v) and v > 0 for v in vars(self).values())
                or not 0 < self.dropout < self.pickup < 1 or self.supply < 5):
            raise ValueError('Invalid relay parameters')


class Driver:
    """Mirror K3 low-side and K15 high-side paths into one coil polarity.

    The off path recharges through the winding and two series diodes.
    The on path uses a saturated transistor while base drive suffices.
    A separate diode carries steady current. Forward drops are estimates.
    """
    def __init__(self, name, winding=Winding(), *, energized=False, boost=True):
        self.drop = {'K3': .9, 'K15': 1.0}[name]
        self.w = winding
        self.boost = boost
        self.on = self.pulled = energized
        self.hold = winding.supply - self.drop - .7
        self.steady = self.hold / winding.ohm
        self.current = self.steady if energized else 0.
        self.cap = (self.drop+.7 if energized else winding.supply-1.4) if boost else 0.
        self.voltage = self.hold if energized else 0.
        self.time = 0.
        self.step_ms = min(.005, 50*winding.henry/winding.ohm,
                           50*winding.ohm*winding.capacitance)

    def advance(self, t):
        if not isfinite(t) or t < self.time:
            raise ValueError('Expected increasing simulated time in ms')
        w = self.w
        while self.time < t:
            dt = min(self.step_ms,t-self.time) / 1000
            old = self.current
            if self.on:
                # Base current through R9 or R21. In the active region the
                # series diode supplies any current the transistor cannot.
                ib = max(0., (self.cap-self.drop-.7)/3300) if self.boost else 0.
                self.voltage = (w.supply + self.cap - self.drop - .2
                                if ib and ib*w.beta >= old else self.hold)
            elif self.boost:
                self.voltage = max(-.7, w.supply-1.4-self.cap)
            else:
                self.voltage = -.7
            target = self.voltage / w.ohm
            self.current = max(0., target + (old-target)*exp(-dt*w.ohm/w.henry))
            avg = .5*(old+self.current)
            if self.boost:
                if self.on:
                    amps = -(min(avg, ib*w.beta)+ib)
                else:
                    amps = avg if self.voltage > -.7 else 0.
                self.cap = min(w.supply-.7, max(0., self.cap + dt*amps/w.capacitance))
            self.time = min(t,self.time+dt*1000)
            if t-self.time < 1e-10:
                self.time = t
            threshold = w.dropout if self.pulled else w.pickup
            if self.pulled != (self.current >= threshold*self.steady):
                self.pulled = not self.pulled
                yield self.time, self.pulled


class ElectricalContacts:
    """Threshold detection followed by explicit mechanical travel and bounce."""
    def __init__(self, timing=Timing(), winding=Winding(), *, energized=False, boost=True):
        self.mechanical = Contacts(timing)
        self.drivers = {k:Driver(n,winding,energized=energized,boost=boost)
                        for k,n in ((1,'K15'),(2,'K3'))}
        self.actual = self.mechanical.actual
        self.history = self.mechanical.history
        self.command = {k:energized for k in self.drivers}
        self.actual.update(self.command)
        self.mechanical.command.update(self.command)

    def advance(self, t):
        edges = [(at,k,v) for k,d in self.drivers.items() for at,v in d.advance(t)]
        for at,k,v in sorted(edges):
            self.mechanical.advance(at)
            self.mechanical.set(at,k,v)
        self.mechanical.advance(t)

    def set(self,t,key,value):
        if self.drivers[key].time != t:
            self.advance(t)
        self.command[key] = self.drivers[key].on = bool(value)

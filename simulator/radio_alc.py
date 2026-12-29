"""Optional synthetic detector and radio feedback. No physical IO."""

from math import sqrt, exp


class RadioALC:
    def __init__(self, mode):
        assert mode in ("Connected", "Open cable", "Slow radio")
        self.mode = mode
        self.actual = self.volts = self.elapsed = 0.0
        self.target = None

    def step(self, dt_ms, requested, port, g, code, held_input=None):
        # 2K drawing-inspired divider. All response constants are test fixtures.
        self.target = (
            5 * (3320 + 10000 * code / 256) / 16800 * 3.32 / 5.10
            if code is not None
            else None
        )
        if not requested:
            self.actual = self.elapsed = self.volts = 0.0
            return 0.0
        self.elapsed += dt_ms
        connected = (
            self.target is not None
            and self.mode != "Open cable"
            and not g & (1 << (port - 1))
        )
        detector = 1.5 * sqrt(self.actual / 50) if held_input is None else held_input
        error = detector - self.target if connected else 0.0
        # Negative ALC. Radio reduces power by 10 dB per volt.
        if connected:
            self.volts = max(-4.0, min(0.0, self.volts - error * dt_ms / 12))
        else:
            self.volts = 0.0
        response = self.volts if self.mode != "Slow radio" or self.elapsed > 15 else 0.0
        self.actual = requested * 10**response
        return self.actual

    def sample(self):
        return min(1023, round(1023 * 1.5 * sqrt(self.actual / 50) / 3.3))

class Transceiver:
    """Synthetic exciter. Power is in W and time in ms. An inhibit pin has no reply."""
    def __init__(self, *, inhibit_ms=2, alc_ms=3, rise_ms=.5, fall_ms=1,
                 overshoot=.25, residual_w=0, acknowledge=False, ignore=False):
        from math import isfinite
        for value in (inhibit_ms,alc_ms,rise_ms,fall_ms,overshoot,residual_w):
            if not isfinite(value) or value<0:raise ValueError('invalid exciter parameter')
        self.inhibit_ms,self.alc_ms=inhibit_ms,alc_ms
        self.rise_ms,self.fall_ms=rise_ms,fall_ms
        self.overshoot,self.residual=overshoot,residual_w
        self.acknowledge,self.ignore=acknowledge,ignore
        self.power=self.elapsed=self.age=self.peak=0.
        self.ack=self.muted=self.request=False
        self.driving=False
        self.alc=RadioALC('Connected')

    def step(self,dt,watts,inhibit,*,port=1,rg=3,p0=None):
        from math import isfinite
        if not isfinite(dt) or dt<=0 or not isfinite(watts) or watts<0 or port not in (1,2):
            raise ValueError('invalid exciter input')
        if bool(inhibit)!=self.request:
            self.request=bool(inhibit)
            self.elapsed=0.
        if self.elapsed+1e-10>=self.inhibit_ms:
            self.muted=self.request and not self.ignore
        self.elapsed+=dt
        self.ack=self.request and self.muted and self.acknowledge
        driving=bool(watts and not self.muted)
        self.age=self.age+dt if driving and self.driving else dt
        self.driving=driving
        if not driving:
            self.alc.step(dt,0,port,rg,p0)
            target=min(watts,self.residual)
        else:
            detector=1.5*sqrt(self.power/50)
            target=self.alc.step(dt,watts,port,rg if self.age>=self.alc_ms else 3,p0,detector)
            target*=1+self.overshoot*exp(-self.age/2)
        tau=self.rise_ms if target>self.power else self.fall_ms
        self.power=target+(self.power-target)*(exp(-dt/tau) if tau else 0)
        if self.power<1e-9:self.power=0.
        self.peak=max(self.peak,self.power)
        return self.power

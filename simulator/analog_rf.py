"""Optional 2011 2K envelope fixture. All levels are simulated, no host I/O."""

from math import exp, isfinite, sqrt


def adc(v):
    return min(1023, max(0, round(v * 1023 / 3.3)))


class Pickup:
    """Three capacitor envelope approximation with a one-way source and 100k load."""

    def __init__(self, forward, knee=0.035, trim=2500):
        if not 0 <= trim <= 5000 or not isfinite(knee) or knee < 0:
            raise ValueError("Invalid detector trim or knee")
        self.knee = knee
        self.v90 = 0.6 if forward else 0.9
        self.top = (30100 if forward else 14700) + trim
        self.bottom = 1 / (1 / (12500 - trim) + 1 / 100000)
        self.cap = (21 if forward else 11) * 1e-9
        self.x = self.y = self.z = 0.0
        self.ref = (
            1 + (1870 + (30100 if forward else 14700) + 2500) * (1 / 10000 + 1 / 100000)
        ) * self.v90

    def step(self, watts, ms):
        # Smooth square-law to linear transition. Knee in detector-output volts.
        # Normalized to the 90 W drawing reference at the middle trim.
        u = self.v90 * sqrt(watts / 90)
        source = (
            self.ref
            * (sqrt(u * u + self.knee**2) - self.knee)
            / (sqrt(self.v90**2 + self.knee**2) - self.knee)
        )
        # Implicit tridiagonal solve. Clamp the diode node only while charging.
        steps = max(1, int(ms / 0.05 + 0.999999))
        h = ms / steps * 1e-3
        a, b, c = 220e-12 / h, 10e-9 / h, self.cap / h
        g, t = 1 / 1870, 1 / self.top
        d = c + t + 1 / self.bottom
        e = b + g + t - t * t / d
        x, y, z = self.x, self.y, self.z
        for _ in range(steps):
            f = b * y + t * c * z / d
            x = max(source, (a * x + g * f / e) / (a + g - g * g / e))
            y = (f + g * x) / e
            z = (c * z + t * y) / d
        self.x, self.y, self.z = x, y, z
        return z


class Peak:
    def __init__(self):
        self.volts = 0.0

    def step(self, v, ms):
        self.volts = max(v, self.volts * exp(-ms / 220))
        return self.volts


class AnalogRF:
    mode = "2K analog"

    def __init__(self, knee=0.035, trim=2500):
        self.channels = [Pickup(f, knee, trim) for f in (True, False, True, False)]
        self.output = Peak()
        self.input = Peak()

    def input_diode(self, leakage=1e-6, slope=.04):
        """Enable a hypothetical D11 response in AN4 only. Default stays ideal."""
        from input_envelope import envelope
        envelope(50,leakage,slope)
        self.diode=(leakage,slope)

    def channel(self, pin, *, gain=1, offset=0, noise=0, stuck=None,
                disconnected=False, seed=1):
        """Optional ADC fault fixture. Offset and uniform noise are in counts."""
        if pin not in (0,1,2,3,4,8) or not all(map(isfinite,(gain,offset,noise))) or min(gain,noise)<0:
            raise ValueError("Invalid detector channel or calibration")
        if stuck is not None and (not isinstance(stuck,int) or not 0<=stuck<=1023):
            raise ValueError("Invalid fixed ADC code")
        if disconnected and stuck is not None:
            raise ValueError("Choose one fault")
        if not hasattr(self,'faults'):
            self.faults={}
        self.faults[pin]=[gain,offset,noise,stuck,disconnected,int(seed)&0xffffffff]

    def _convert(self,pin,volts):
        config=getattr(self,'faults',{}).get(pin)
        if config is None:
            return adc(volts)
        gain,offset,noise,stuck,disconnected,seed=config
        if stuck is not None:
            return stuck
        if noise:
            # Independent reproducible sequences survive virtual snapshots.
            seed=config[5]=(1664525*seed+1013904223)&0xffffffff
            offset+=noise*(2*seed/4294967296-1)
        signal=0 if disconnected else gain*volts*1023/3.3
        return min(1023,max(0,round(signal+offset)))

    def step(self, watts, pa_rho, ant_rho, drive, ms, *, antenna_watts=None):
        if antenna_watts is None:
            antenna_watts = watts
        if not isfinite(antenna_watts) or antenna_watts < 0:
            raise ValueError("Invalid antenna power")
        if (
            not all(map(isfinite, (watts, pa_rho, ant_rho, drive, ms)))
            or min(watts, drive) < 0
            or not 0 < ms <= 100
            or not 0 <= pa_rho <= 1
            or not 0 <= ant_rho <= 1
        ):
            raise ValueError("Invalid virtual RF sample")
        levels = [
            ch.step(v, ms)
            for ch, v in zip(
                self.channels, (watts, watts * pa_rho**2, antenna_watts, antenna_watts * ant_rho**2)
            )
        ]
        if hasattr(self,'diode'):
            from input_envelope import envelope
            vin=envelope(drive,*self.diode)
        else:
            vin=1.5 * sqrt(drive / 50)
        levels.extend([self.input.step(vin, ms),
                       self.output.step(levels[0], ms)])
        return [self._convert(pin,v) for pin,v in zip((0,1,2,3,4,8),levels)]

class FilterRF(AnalogRF):
    """Optional lossless low-pass sensitivity fixture. Matched termination only.
    2K uses sheet 4 nominal L/C. Smaller boards use assumed edges in kHz.
    """
    small_edges = dict(zip((512,256,128,64,32,16,8,4,2,1,0x8080),
                           (2500,5000,8500,12000,16500,20000,23500,27000,33000,60000,8500)))


    def sample(self, m, large, khz, watts, drive, ms):
        if khz <= 0 or not isfinite(khz):
            raise ValueError("Expected positive RF frequency")
        self.selection = ((m.i2c.word(33)>>10)&7 if large else m.i2c.word(34))
        edge = self.small_edges.get(self.selection)
        # With overlapping or absent groups use an explicit open-load scenario.
        if large:
            from filter_2k import scattering
            self.undefined = self.selection==7
            self.passed = (0 if self.undefined else
                           min(1,abs(scattering(self.selection,khz)[1])**2))
        else:
            self.undefined = edge is None
            self.passed = 0 if not edge else 1/(1+(khz/edge)**14)
        values = self.step(watts,sqrt(1-self.passed),0,drive,ms,
                           antenna_watts=watts*self.passed)
        m.adc[:5] = values[:5]
        m.adc[8] = values[5]
        return values

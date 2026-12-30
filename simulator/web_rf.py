"""Web RF fixture. Drawing-based estimates, not safe hardware limits."""
from math import exp, sqrt
from radio_alc import RadioALC

from board_profiles import FAMILIES

LEVELS = {family: board.levels for family,board in FAMILIES.items()}

class Load:
    def __init__(self,r,x):
        self.z = complex(r,x)

    def impedance(self,f):
        return self.z


def pa_forward_gain(name, operate, series=0):
    """Stock CPU1 mean AN0 multiplier, in percent. Never applied to AUTO."""
    if name.endswith(".pk1"):
        if operate or name in ("17_05_11_A.pk1", "16_03_16_A_3s.pk1",
                               "14_10_11_D.pk1", "12_05_12_G.pk1", "120512_I.pk1",
                               "120512_Jq.pk1", "10_11_12_B.pk1", "231112_H.pk1", "19_03_13_R.pk1"):
            return 150
        return 135
    if operate or name == "14_10_15_A_15s.pk2":
        return 163
    if name == "31_07_18_C_15s.pk2":
        return 148
    if name == "29_04_25_A_T.pk4" and series == 1:
        return 163
    return 165


class FrontEnd:
    def __init__(self, family):
        self.levels=LEVELS[family]
        self.reference_v=FAMILIES[family].reference_v

        self.ramp_w=0.
        self.radio=RadioALC("Open cable")
        self.delay=0
        self.peak=self.fast=self.cap=self.out=self.actual=0.
        self.pin=False
        self.ceiling=self.levels[-1]
        self.held=0.
        self.clipped=False

    def consumption(self, watts, volts):
        # Illustrative class-B-like backoff, normalized to the selected PA.
        # No clipping of current to the ADC range or supervisor thresholds.
        if volts<=1 or watts<=0:
            return 0.,0.
        efficiency=min(.68, .68*sqrt(watts/self.levels[-1])*self.reference_v/volts)
        amps=.5+watts/(volts*efficiency)
        return amps,amps*volts-watts

    def ramp(self, request, counts, centered):
        # Optional virtual test source only. The measured current, ADC and
        # guest protection paths remain untouched. Called at 0.5 ms intervals.
        span=counts-512 if centered else counts
        target=460 if centered else 540
        if span < target-3:
            self.ramp_w+=.1
        elif span > target:
            self.ramp_w-=.2
        self.ramp_w=max(0.,min(request,self.ramp_w))
        return self.ramp_w

    def detectors(self, chip, forward, pa_ratio, ant_ratio, dt):
        # AN8 is a peak envelope, so decay in voltage, not watts.
        self.held=max(forward,self.held*exp(-dt/220))
        chip.adc[8]=min(1023,round(self.held))
        self.clipped=forward>1023
        f=min(1023,round(forward))
        chip.adc[:4]=[f,round(f*pa_ratio),f,round(f*ant_ratio)]

    def configure(self, connected, delay):
        mode="Connected" if connected else "Open cable"
        if mode!=self.radio.mode or self.delay!=delay:
            self.radio=RadioALC(mode)
            self.delay=delay

    def output(self, gain, level):
        self.ceiling=self.levels[min(level or 0,len(self.levels)-1)]
        linear=self.actual*10**(gain/10)
        # Smooth transition between small-signal gain and saturation.
        return linear/(1+(linear/self.ceiling)**6)**(1/6)

    def sample(self, dt, watts, port, chip, operate, *, pickup_ok=True):
        self.actual=self.radio.step(dt,watts,port,
            chip.lines.get(6,3) if operate and self.radio.elapsed>=self.delay else 3,
            chip.pots[0], held_input=None if pickup_ok else 0.0)
        self.sensed=self.actual if pickup_ok else 0.0
        vin=1.5*sqrt(self.sensed/50)
        self.peak=max(vin,self.peak*exp(-dt/220))
        chip.adc[4]=min(1023,round(self.peak*1023/3.3))
        return self.actual

    def protect(self,dt,operate,detector, *, pickup_ok=True):
        # D11 discharge. Model the direct inhibit separately from the
        # thresholded D1/C1 output. Saturation and charging are approximations.
        vin=max(1.5*sqrt(self.actual/50) if pickup_ok else 0.0, self.fast*exp(-dt/.0463))
        reference=1.5*sqrt(detector.watts_limit/50)
        error=vin-reference
        target=vin+error*1000/4.02
        self.out=min(11.5,max(0.,target+(self.out+vin-self.fast-target)*exp(-dt/10)))
        self.fast=vin
        # Approximate D2 as a 5.1 V clamp. Above the knee C1 sees R1 alone.
        knee=5.1*(1+1/4.7)
        remaining=dt
        if self.cap>knee:
            from math import log
            t=min(dt,.47*log((self.cap-5.1)/(knee-5.1)))
            self.cap=5.1+(self.cap-5.1)*exp(-t/.47)
            remaining-=t
        self.cap=max(self.cap*exp(-remaining/2.679),self.out-.65)
        self.pin=self.cap*4.7/5.7>(.85 if self.pin else 1.41)
        detector.inhibit=bool(operate and error>0)
        detector.pins={"Drive trip"} if self.pin and (operate or detector.pins) else set()
        return detector.pins.copy()

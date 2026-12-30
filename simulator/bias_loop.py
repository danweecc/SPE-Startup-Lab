"""Optional offline bias feedback. All dynamic parameters are sensitivity inputs."""
from dataclasses import dataclass
from math import ceil, exp, isfinite, sqrt
from comparators import DRIVE, SWR


@dataclass
class BiasLoop:
    recovery_ms: float = .45
    decay_ms: float = .025
    detector_ms: float = .05
    hold_ms: float = .5
    floor_w: float = 1
    substep_ms: float = .01
    pin_ms: float = 0

    def __post_init__(self):
        if any(not isfinite(x) or x <= 0 for x in
               (self.recovery_ms, self.decay_ms, self.detector_ms, self.floor_w, self.substep_ms)):
            raise ValueError("positive time constants and forward floor required")
        if any(not isfinite(x) or x < 0 for x in (self.hold_ms, self.pin_ms)):
            raise ValueError("invalid hold")
        self.reset()

    def reset(self):
        self.amplitude = self.envelope = self.remaining = 0.
        self.trips = self.returns = self.crossings = 0
        self.above = False
        self.cut = False
        self.raw = set()
        self.pin_time = {DRIVE: 0., SWR: 0.}
        self.pins = set()
        self.peak = 0.

    def step(self, dt_ms, detector, drive_w, available_w, ratio, permit):
        """Observe drive upstream and the reflected bridge after gain.

        Return average forward power for ADC/thermal feedback. Latch short
        comparator reports for one CPU slice once their filter time elapses.
        """
        if not (isfinite(dt_ms) and dt_ms > 0 and isfinite(drive_w) and drive_w >= 0
                and isfinite(available_w) and available_w >= 0 and ratio >= 1):
            raise ValueError("invalid RF stimulus")
        n = ceil(dt_ms / self.substep_ms)
        dt = dt_ms/n
        rise = exp(-dt/self.recovery_ms)
        fall = exp(-dt/self.decay_ms)
        discharge = exp(-dt/self.detector_ms)
        rho = (ratio-1)/(ratio+1) if isfinite(ratio) else 1
        threshold = (detector.swr_limit-1)/(detector.swr_limit+1)
        total = self.peak = 0.
        self.pins.clear()
        root = sqrt(available_w)
        for _ in range(n):
            self.raw.clear()
            if drive_w > detector.watts_limit:
                self.raw.add(DRIVE)
            if (detector.sense_swr and self.envelope**2 >= self.floor_w
                    and self.envelope*rho > self.envelope*threshold):
                self.raw.add(SWR)
            for key in self.pin_time:
                self.pin_time[key] = self.pin_time[key]+dt if key in self.raw else 0.
                if key in self.raw and self.pin_time[key]+1e-12 >= self.pin_ms:
                    self.pins.add(key)
            if self.raw:
                self.remaining = self.hold_ms
            cut = bool(self.raw or self.remaining > 1e-12)
            self.trips += int(cut and not self.cut)
            self.returns += int(not cut and self.cut and permit and available_w > 0)
            self.cut = cut
            if not self.raw:
                self.remaining = max(0., self.remaining-dt)
            self.amplitude = (self.amplitude*fall if cut or not permit else
                              1-(1-self.amplitude)*rise)
            signal = root*self.amplitude
            self.envelope = max(signal, self.envelope*discharge)
            power = signal*signal
            self.crossings += int(not self.above and power >= self.floor_w)
            self.above = power >= self.floor_w
            self.peak = max(self.peak, power)
            total += power
        detector.inhibit = self.cut
        detector.raw = self.raw.copy()
        detector.pins = self.pins.copy()
        return total/n

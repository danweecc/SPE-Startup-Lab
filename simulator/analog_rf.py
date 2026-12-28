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

    def step(self, watts, pa_rho, ant_rho, drive, ms):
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
                self.channels, (watts, watts * pa_rho**2, watts, watts * ant_rho**2)
            )
        ]
        return [adc(v) for v in levels] + [
            adc(self.input.step(1.5 * sqrt(drive / 50), ms)),
            adc(self.output.step(levels[0], ms)),
        ]

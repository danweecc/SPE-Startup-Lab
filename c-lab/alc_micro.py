"""Microsecond 2K ALC envelope and passive PA sensitivity. Offline only."""

from collections import deque
from math import exp, pi, sqrt


def reference(code):
    if not 0 <= code <= 255:
        raise ValueError(code)
    return 5 * (3320 + 10000 * code / 256) / 16800 * 3320 / 5100


def error_stage(det, code):
    gain = 1e6 / (180000 + 1780 * 3320 / 5100)
    return min(10, (1 + gain) * det - gain * reference(code))


def onset(code, diode=0.6):
    g = 1e6 / (180000 + 1780 * 3320 / 5100)
    return 50 * ((g * reference(code) + diode) / (1 + g) / 1.5) ** 2


class Loop:
    """Input detector, linear feedback with clipped op-amp, optional radio."""

    def __init__(self, us=5, delay_us=500, response_us=1000):
        if us <= 0 or delay_us < 0 or response_us <= 0:
            raise ValueError()
        self.delay = deque([0.0] * round(delay_us / us))
        self.drive = self.det = self.pep = self.history = self.negative = 0.0
        self.rf = 1 - exp(-us / response_us)
        self.fall = exp(-us / (22.1 + 90.9 * 33 / 123.9))
        self.hold = exp(-us / 220000)
        self.slow = 1 - exp(-us / 488330)
        self.clip = 1 - exp(-us / 18330)
        self.us = us

    def step(self, requested, code, connected=True):
        # Magnitudes within U22B, negative output at TP8
        self.delay.append(self.negative if connected else 0.0)
        target = requested * 10 ** (-self.delay.popleft())
        self.drive += (target - self.drive) * self.rf
        self.det = max(1.5 * sqrt(self.drive / 50), self.det * self.fall)
        self.pep = max(self.det, self.pep * self.hold)
        i = max(0, error_stage(self.det, code) - 0.6) / 1500
        ideal = (i + self.history / 39000) / (1 / 39000 + 1 / 1e6)
        self.negative = min(10, ideal)
        if ideal <= 10:
            self.history += (i * 1e6 - self.history) * self.slow
        else:
            self.history += (10 - self.history) * self.clip
        return self.drive


def passive(khz, rin=6, rout=12, turns=0, crss=15):
    """Differential reduced two-port. turns is signed winding voltage ratio."""
    if min(khz, rin, rout) <= 0 or not 0 <= crss <= 220:
        raise ValueError()
    w = 2j * pi * khz * 1000
    y = w * crss * 1e-12 / 2
    # Coupling capacitors are RF shorts here. The two banks of damping
    # resistors give 6 ohms across the gate pair.
    a = 1 / rin + 1 / 6 + w * (350 - crss) * 1e-12 / 2 + y + w * 150e-12
    b = 1 / rout + w * (220 - crss) * 1e-12 / 2 + y
    c = -y
    if turns:
        a += 1 / 30
        b += turns**2 / 30
        c -= turns / 30
    return 4 * abs(c / (a * b - c * c)) ** 2 / (rin * rout)


def sweep():
    for code in (0, 76, 78, 135):
        for req in (5, 8, 30, 65):
            for cable, delay in [("open", 0), ("fast", 500), ("slow", 15000)]:
                for us in (1, 5, 10, 50, 500):
                    m = Loop(us, delay)
                    m.drive = req
                    first = None
                    peak = 0
                    low = req
                    for t in range(0, 80000, us):
                        p = m.step(req, code, cable != "open")
                        if m.negative >= 0.1 and first is None:
                            first = t
                        if t >= 60000:
                            peak = max(peak, p)
                            low = min(low, p)
                    last = m.negative
                    # Forced removal, separate detector from radio release
                    m.drive = 0
                    for _ in range(10000 // us):
                        m.step(0, code)
                    yield [
                        code,
                        req,
                        cable,
                        us,
                        round(onset(code), 3),
                        first,
                        round(low, 4),
                        round(peak, 4),
                        round(-last, 4),
                        round(-m.negative, 4),
                        round(m.pep, 4),
                    ]


if __name__ == "__main__":
    import csv
    import sys
    from pathlib import Path

    d = Path(sys.argv[1])
    with open(d / "alc-loop.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "P0 W radio us onset_W first_TP8_us final20_min_W final20_max_W TP8_V after10ms_V pep10ms_V".split()
        )
        w.writerows(sweep())
    with open(d / "off-path.csv", "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow("kHz Rin Rout turns Crss_pF power_ratio watts_at_8W".split())
        for freq in (1850, 3550, 7140, 14060, 21010, 28500, 50100):
            for rin, rout in [(6, 12), (12, 25), (25, 50)]:
                for turns in (0, 0.25, 0.5, 1, -1):
                    for cap in (5, 15, 30):
                        v = passive(freq, rin, rout, turns, cap)
                        w.writerow([freq, rin, rout, turns, cap, v, 8 * v])

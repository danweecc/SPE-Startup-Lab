"""Uncalibrated offline PA branches. Seconds, degrees C, A and W."""

import math


class Modules:
    def __init__(self, count, temp):
        self.temp = [temp] * count
        self.trim = [1.0] * count
        self.connected = [True] * count
        self.currents = [0.0] * count
        self.gate = 0.0
        self.residual_per_c = 0.001
        self.tau_on = 0.001
        self.tau_off = 0.0002

    def update(self, dt, command, vpa):
        self.gate += (float(command) - self.gate) * -math.expm1(
            -dt / (self.tau_on if command else self.tau_off)
        )
        # A deliberately small residual slope after compensation, not a part spec.
        for j, t in enumerate(self.temp):
            drift = max(0.0, 1 + self.residual_per_c * (t - 25))
            self.currents[j] = (
                0.5
                / len(self.temp)
                * self.trim[j]
                * drift
                * self.gate
                * min(1, max(0, vpa) / 5)
                if self.connected[j] and command
                else 0.0
            )
        return sum(self.currents)

    def heat(self, dt, sink, loss):
        active = sum(self.connected)
        total = sum(self.currents)
        for j, t in enumerate(self.temp):
            fraction = (
                self.currents[j] / total
                if total
                else self.connected[j] / max(1, active)
            )
            self.temp[j] += (sink + loss * fraction * 0.08 - t) * -math.expm1(-dt / 4)

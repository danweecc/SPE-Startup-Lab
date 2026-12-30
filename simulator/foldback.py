"""Illustrative reflected-power limit for an exciter in standby pass-through."""
from math import exp, isfinite


class Foldback:
    def __init__(self, knee=2., attack_ms=2., recovery_ms=50.):
        if not all(map(isfinite, (knee, attack_ms, recovery_ms))) or (
                knee <= 1 or min(attack_ms, recovery_ms) <= 0):
            raise ValueError("Invalid exciter response")
        self.limit = ((knee-1)/(knee+1))**2
        self.attack, self.recovery = attack_ms, recovery_ms
        self.factor = 1.

    def step(self, request, rho, dt_ms, active=True):
        target = self.limit/(rho*rho) if rho*rho > self.limit else 1.
        tau = self.attack if target < self.factor else self.recovery
        self.factor = target + (self.factor-target)*exp(-dt_ms/tau)
        return request*self.factor if active else request

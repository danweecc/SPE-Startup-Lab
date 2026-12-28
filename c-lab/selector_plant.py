"""Offline selector wiring. Fit points are model assumptions, never EEPROM reads."""

import csv
from functools import lru_cache
from pathlib import Path


@lru_cache(maxsize=1)
def knots():
    path = Path(__file__).resolve().parents[1] / "hardware/power-study/power-path.csv"
    with path.open() as f:
        return {
            r["build"]: tuple(int(r[k]) for k in ("low", "mid", "max"))
            for r in csv.DictReader(f)
            if r["case"] == "default" and r["step"] == "0" and r["low"]
        }


class SupplyPins:
    def __init__(self, name):
        self.two = name.endswith("pk1")
        self.taurus = name.endswith("pk4")
        self.codes = None if self.two else knots()[name]
        self.force = {}
        self.fault = "normal"
        self.last = None
        self.edges = []
        self.ra6_mismatch = False

    def inject(self, fault):
        overrides = {
            "normal": {},
            "off": {"rf0": int(not self.two)},
            "low": {"rg": 3} if self.two else {"p1": self.codes[0]},
            "high": {"rg": 0} if self.two else {"p1": self.codes[-1]},
        }
        if fault not in overrides:
            raise ValueError("Unknown virtual selector fault")
        self.force = overrides[fault]
        self.fault = fault

    def read(self, r, rails):
        bit = self.force.get("rf0", r.p.lines.get(5, 0) & 1)
        enabled = bit == int(self.two)
        rg = self.force.get("rg", r.p.lines.get(6, 0) & 3)
        code = self.force.get("p1", r.m.pots[1])
        ra6 = self.force.get("ra6", (r.m.lines.get(0, 0) >> 6) & 1)
        self.ra6_mismatch = bool(
            self.taurus and code is not None and ra6 != int(code >= self.codes[2])
        )
        sample = (bit, rg, code, ra6, r.m.pots[0])
        if sample != self.last:
            self.edges.append((r.time, *sample))
            if len(self.edges) > 512:
                del self.edges[:256]
            self.last = sample
        if not enabled:
            return 0.0
        if self.two:
            # Unobserved 10 is a deliberate open-circuit fault in this fixture.
            return 0.0 if rg == 2 else rails[{0: 2, 1: 1, 3: 0}[rg]]
        if code is None:
            return 0.0
        a, b, c = self.codes
        x, y, z = rails
        if code <= a:
            return x
        if code >= c:
            return z
        if code < b:
            return x + (y - x) * (code - a) / (b - a)
        return y + (z - y) * (code - b) / (c - b)

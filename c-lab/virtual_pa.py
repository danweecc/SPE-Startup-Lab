"""Fixture only. Outputs sensor samples, never a power-enable signal."""

import math
from plant import Plant


class VirtualPA:
    def __init__(self, name, drive, cooling, temp):
        if not all(type(x) in (int, float) for x in (drive, cooling, temp)) or not (
            0 <= drive <= 100 and 0 <= cooling <= 1 and 0 <= temp <= 150
        ):
            raise ValueError("Check drive, cooling and temperature")
        self.two = name.endswith("pk1")
        self.limit = (
            2000
            if self.two
            else (
                1300 if name.endswith("pk2") else 1000 if name.endswith("pk5") else 1500
            )
        )
        self.rails = (30, 35, 48) if self.two else (32, 38, 48)
        self.drive, self.cooling = drive, cooling
        self.sink = Plant(ambient=23)
        self.sink.temp = temp
        self.sink.speed = 1
        self.rail = 48.0
        self.bias_ms = 0
        self.gain_control = 1.0
        self.output = {}
        self.bridge = False
        self.sensing = False
        from comparators import Comparators

        self.trips = Comparators(pin_hold_ms=5, bias_hold_ms=5)

    def tick(self, r):
        drive = getattr(r, "source_drive", self.drive)
        level = r.get(118)
        target = self.rails[level]
        self.rail += (target - self.rail) * (
            -math.expm1(-0.5 / (60 if target > self.rail else 300))
        )
        tx = r.mode == "TX" and not (r.p.port[5] & 4096) and not r.get(96)
        if self.bridge:
            from comparators import DRIVE, SWR

            l, c, h = r.contacts.network
            z = (
                r.network(r.get(108), r.load, l, c, h)
                if h is not None and r.get(108)
                else r.load
            )
            rho = abs((z - 50) / (z + 50))
            ratio = (1 + rho) / max(1e-9, 1 - rho)
            # Inhibiting the PA does not remove the external radio's drive.
            # Continue sensing a keyed source while its digital input qualifies.
            self.sensing = tx or (self.sensing and not (r.p.port[5] & 4096))
            pins = self.trips.step(
                0.5, self.sensing and drive > 0, self.sensing, drive, ratio
            )
            r.apply_pins(int(DRIVE in pins) + 2 * int(SWR in pins))
        tx = tx and not self.trips.inhibit and (r.m.port[0] & 0xC000) == 0xC000
        self.bias_ms = (self.bias_ms + 0.5) if tx and abs(self.rail - target) < 1 else 0
        bias = self.bias_ms >= 4
        ceiling = self.limit * (0.35, 0.65, 1)[level]
        # Optional first-order virtual exciter response. The comparator samples
        # the unattenuated input conservatively and can inhibit bias immediately.
        feedback = getattr(r, "prefs", {}).get("alc", False)
        nominal = drive * 50
        goal = min(1.0, ceiling * 0.98 / max(nominal, 1)) if bias and feedback else 1.0
        tau = 4 if goal < self.gain_control else 45
        self.gain_control += (goal - self.gain_control) * (-math.expm1(-0.5 / tau))
        actual = drive * (self.gain_control if feedback else 1.0)
        requested = actual * 50 if self.bias_ms >= 8 else 0.0
        watts = min(ceiling, requested)
        current = 0.5 if bias else 0.0
        for _ in range(4):
            v = self.rail - 0.05 * current
            current = min(55.0, (0.5 if bias else 0.0) + watts / (0.68 * v))
        v = self.rail - 0.05 * current
        watts = min(watts, 0.68 * v * max(0, current - 0.5))
        heat = 4 + v * current - watts
        self.sink.heat(0.0005, heat, self.cooling)
        through = (
            drive
            if r.get(144)
            and not r.p.port[5] & 4096
            and not r.get(96)
            and not r.m.report()["fault"]
            else 0
        )
        f = min(1023, round(math.sqrt(512 * (watts + through))))
        l, c, h = r.contacts.network
        seen = (
            r.network(r.get(108), r.load, l, c, h)
            if f and h is not None and r.get(108)
            else r.load
        )

        def reflection(z):
            return round(f * abs((z - 50) / (z + 50)))

        r.m.adc[2:8] = [
            f,
            reflection(seen),
            reflection(r.load),
            round(3 * self.sink.temp),
            round(10 * v),
            round(10 * current),
        ]
        self.output = dict(
            rail=round(v, 2),
            amps=round(current, 2),
            watts=round(watts, 1),
            through_w=through,
            swr_atu=round((f + reflection(seen)) / max(1, f - reflection(seen)), 2)
            if f
            else None,
            swr_ant=round((f + reflection(r.load)) / max(1, f - reflection(r.load)), 2)
            if f
            else None,
            bias=bias,
            an4=round(1023 * math.sqrt(actual / 242)) if not r.p.port[5] & 4096 else 0,
            reduction=round(drive - actual, 2),
            source_drive=round(drive, 3),
            effective_drive=round(actual, 2),
            bias_ms=self.bias_ms,
            analog_inhibit=self.trips.inhibit,
            alc=round(max(0, requested - watts), 1),
            heat=round(heat, 1),
            temp=round(self.sink.temp, 3),
        )

"""Fixture only. Outputs sensor samples, never a power-enable signal."""

import math

from plant import Plant


def efficiency(watts, volts, rating, full_voltage):
    """Illustrative class-B backoff curve, not measured device parameters."""
    if not volts or not watts:
        return 0.0
    return min(0.68, 0.68 * math.sqrt(watts / rating) * full_voltage / volts)


class VirtualPA:
    def __init__(
        self, name, drive, cooling, temp, *, supervised=False, discharge_ms=500
    ):
        if not all(type(x) in (int, float) for x in (drive, cooling, temp)) or not (
            0 <= drive <= 100 and 0 <= cooling <= 1 and 0 <= temp <= 150
        ):
            raise ValueError("Check drive, cooling and temperature")
        self.name = name
        self.selector = None
        self.alc_loop = None
        self.two = name.endswith("pk1")
        self.limit = (
            2000
            if self.two
            else (
                1300 if name.endswith("pk2") else 1000 if name.endswith("pk5") else 1500
            )
        )
        self.rails = (30, 35, 48) if self.two else (32, 38, 48)
        if type(discharge_ms) not in (int, float) or not 50 <= discharge_ms <= 2000:
            raise ValueError("Discharge constant must be 50 to 2000 ms")
        self.discharge_ms = discharge_ms
        self.supervised = supervised
        if supervised and name.endswith("pk2"):
            from rail_feedback import RX_13

            self.rails = RX_13
        self.override_v = None
        self.freeze_samples = False
        self.fixed_an1 = None
        self.sample_count = 0
        self.drive, self.cooling = drive, cooling
        self.sink = Plant(ambient=23)
        self.sink.temp = temp
        self.sink.speed = 1
        self.rail = 0.0 if supervised else 48.0
        from pa_modules import Modules

        self.modules = Modules(6 if self.two else 1, temp)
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
        state = reason = 0
        if self.supervised:
            from settings import SIM

            cmd = r.p.c.get(SIM + 960 * 4)
            if getattr(r.p, "strict", False):
                if self.selector is None:
                    from selector_plant import SupplyPins

                    self.selector = SupplyPins(self.name)
                target = self.selector.read(r, self.rails)
            else:
                target = self.rails[cmd - 1] if 1 <= cmd <= 3 else 0.0
            state = r.p.c.get(SIM + 972 * 4)
            reason = r.p.c.get(SIM + 976 * 4)
            mask = (
                (r.p.lines.get(1, 0) >> 14) & 3
                if self.selector
                else r.p.c.get(SIM + 988 * 4)
            )
            qualified = r.p.c.get(SIM + 984 * 4)

            for i, x in enumerate(self.rails):
                if not getattr(r.p, "strict", False):
                    r.p.c.put(SIM + (961 + i) * 4, round(10 * x))
        tau = 60 if target > self.rail else 300
        if self.supervised and not target:
            tau = self.discharge_ms
        self.rail += (target - self.rail) * -math.expm1(-0.5 / tau)
        if self.supervised and self.override_v is not None:
            self.rail = self.override_v
        tx = r.mode == "TX" and not (r.p.port[5] & 4096) and not r.get(96)
        if self.selector:
            # Strict plant observes the CPU1 latch, PTT pin and contacts.
            # RA7 is monitored only. Its physical destination remains unresolved.
            settled = not r.contacts.pending and all(
                r.contacts.actual.get(k, False) == v
                for k, v in r.contacts.command.items()
            )
            tx = settled and not (r.m.lines.get(5, 2) & 2) and not (r.p.port[5] & 4096)
        if getattr(r, "transfer", None) is not None:
            tx = tx and r.get(182) == r.get(183) == 3 and not r.get(180)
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
        from bias_path import bias_path

        request = tx and (
            not self.supervised
            or (
                state == 3
                and mask == 1 + r.get(41)
                and qualified == cmd == level + 1
                and not reason
            )
        )
        if self.selector:
            # A selector fault is invisible to the virtual PA until the actual
            # rail or inhibit outputs change. Firmware reports are diagnostic.
            request = tx and mask == 1 + r.get(41)
        gate = bias_path(request, self.trips.inhibit, self.rail)
        tx = gate.drain_available and (r.m.port[0] & 0xC000) == 0xC000
        self.bias_ms = (
            (self.bias_ms + 0.5)
            if tx and (self.selector or abs(self.rail - target) < 1)
            else 0
        )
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
        if self.selector and feedback and r.m.pots[0] is not None:
            from alc_micro import Loop

            if self.alc_loop is None:
                self.alc_loop = Loop(us=50)
            for _ in range(10):
                actual = self.alc_loop.step(
                    drive if not r.p.port[5] & 4096 else 0, r.m.pots[0]
                )
        else:
            self.alc_loop = None
        requested = actual * 50 if self.bias_ms >= 8 else 0.0
        watts = min(ceiling, requested)
        idle = 0.5 if bias else 0.0
        if self.supervised:
            idle = self.modules.update(0.0005, gate.positive and tx, self.rail)
            watts *= sum(self.modules.connected) / len(self.modules.temp)
            if not any(self.modules.connected):
                bias = False
        current = idle
        for _ in range(5):
            v = max(0.0, self.rail - 0.05 * current)
            eff = (
                efficiency(watts, v, self.limit, self.rails[-1])
                if self.supervised
                else 0.68
            )
            current = min(
                55.0,
                idle + (watts / (eff * v) if v and watts else 0.0),
            )
        v = max(0.0, self.rail - 0.05 * current)
        watts = min(watts, eff * v * max(0, current - idle))
        heat = 4 + v * current - watts + (actual if self.supervised and watts else 0)
        if self.supervised and not self.freeze_samples:
            self.sample_count = self.sample_count % 0xFFFFFF + 1
            r.p.adc[1] = (
                min(1023, round(v / 0.0782))
                if self.fixed_an1 is None
                else self.fixed_an1
            )
            if not getattr(r.p, "strict", False):
                r.p.c.put(SIM + 964 * 4, self.sample_count)
        self.sink.heat(0.0005, heat, self.cooling)
        if self.supervised:
            self.modules.heat(0.0005, self.sink.temp, max(0, heat - 4))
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
            target_v=target,
            supply_pins=self.selector.last if self.selector else None,
            selector_fault=self.selector.fault if self.selector else None,
            ra6_mismatch=self.selector.ra6_mismatch if self.selector else False,
            supervision=("off", "starting", "settling", "stable", "draining", "fault")[
                state
            ]
            if self.supervised
            else "legacy",
            rail_fault=("none", "stale", "high", "low", "timeout", "stuck", "invalid")[
                reason
            ],
            efficiency_pct=round(100 * watts / (v * current), 1)
            if current and v
            else 0,
            amps=round(current, 2),
            watts=round(watts, 1),
            through_w=through,
            swr_atu=round((f + reflection(seen)) / max(1, f - reflection(seen)), 2)
            if f
            else None,
            swr_ant=round((f + reflection(r.load)) / max(1, f - reflection(r.load)), 2)
            if f
            else None,
            inhibit_mask=mask if self.supervised else None,
            branch_temp=[round(t, 2) for t in self.modules.temp],
            quiescent_a=round(idle, 3),
            gate_fraction=round(self.modules.gate, 4),
            bias_request=request,
            gate_command=gate.positive,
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

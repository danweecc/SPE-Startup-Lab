"""Offline sensitivity model. It cannot grant PA permission or access hardware."""

from dataclasses import dataclass, replace
from math import exp, isfinite

from comparators import Comparators
from radio_alc import RadioALC
from relay_bank import Contacts, Timing


@dataclass(frozen=True)
class Fixture:
    drive: float = 8
    gain: float = 50
    ceiling: float = 400
    decay: float = 1.5
    threshold: float = 0.1
    cable: str = "Connected"
    delay: float = 2
    hold: float = 5
    supply_decay: float = 30
    filter_loss: float = 0.97

    decoder: bool = False
    shunt: str = "insert"
    recovery_ms: float = 0
    off_ratio: float = 0

    def __post_init__(self):
        if self.shunt not in ("insert", "direct", "open"):
            raise ValueError("unknown shunt topology")
        if (
            not all(
                isfinite(x) and x >= 0
                for x in (
                    self.recovery_ms,
                    self.off_ratio,
                    self.drive,
                    self.gain,
                    self.ceiling,
                    self.decay,
                    self.threshold,
                    self.delay,
                    self.hold,
                    self.supply_decay,
                    self.filter_loss,
                )
            )
            or self.off_ratio > 1
            or self.filter_loss > 1
            or self.cable not in ("Connected", "Slow radio", "Open cable")
        ):
            raise ValueError("Invalid RF fixture")


class PowerTail:
    def __init__(self, ms):
        self.factor = exp(-0.5 / ms) if ms else 0
        self.watts = 0.0

    def step(self, target):
        self.watts = max(target, self.watts * self.factor)
        return self.watts


class Monitor:
    """Track both command time and subsequent movement, including bounce."""

    def __init__(self, threshold):
        self.threshold = threshold
        self.events = []
        self.last = {}
        self.moving = {}

    def sample(self, t, contacts, powers):
        for k, v in contacts.command.items():
            power = powers(k)
            if self.last.get(k, v) != v:
                self.events.append(
                    dict(
                        ms=t,
                        contact=k,
                        level=int(v),
                        command_w=power,
                        peak_w=power,
                        first_overlap=t if power > self.threshold else None,
                    )
                )
                self.moving[k] = self.events[-1]
            if k in self.moving:
                x = self.moving[k]
                x["peak_w"] = max(x["peak_w"], power)
                if power > self.threshold and x["first_overlap"] is None:
                    x["first_overlap"] = t
                if k not in contacts.pending and contacts.actual.get(k, False) == v:
                    x["settled"] = t
                    del self.moving[k]
            self.last[k] = v


class PathModel:
    """One tick is 0.5 ms. Stock application traces are read-only inputs."""

    def __init__(self, spec=Fixture(), timing=Timing(5, 3, 1)):
        self.spec = spec
        self.contacts = Contacts(timing)
        self.monitor = Monitor(spec.threshold)
        self.tail = PowerTail(spec.decay)
        self.supply = PowerTail(spec.supply_decay)
        self.radio = RadioALC(spec.cable)
        self.trip = Comparators(
            swr_delay_ms=spec.delay,
            drive_delay_ms=spec.delay,
            pin_hold_ms=spec.hold,
            bias_hold_ms=spec.hold,
        )
        self.now = 0
        self.state = {}
        self.words = None
        self.released_at = None

    def step(self, row, carrier=True, swr=1.0, supply=True):
        # Inputs use bias_probe tuple layout. The original pins are observed.
        _, rf1, rf0, ra7, rg14, kout, a, b, f, alc, p0, p1, pins, g, kin, rd7 = row
        t = self.now
        self.now += 0.5
        c = self.contacts
        c.advance(t)
        words = (a, b, f, kout, kin, rd7)
        if self.words != words:
            code = (b >> 10) & 7
            filters = (1 << code if code < 7 else 0) if self.spec.decoder else f
            for label, value, n in [
                ("KIN", kin, 1),
                ("K_OUT", kout, 1),
                ("INPUT", rd7, 1),
                ("F", filters, 7 if self.spec.decoder else 16),
                ("L", b, 7),
                ("C", a, 10),
                ("ANT", a >> 10, 6),
                ("SIDE", b >> 8, 2),
            ]:
                for i in range(n):
                    c.set(t, label + str(i) if n > 1 else label, (value >> i) & 1)
            c.advance(t)
            self.words = words
        spec = self.spec
        drive = self.radio.step(
            0.5,
            spec.drive if carrier else 0,
            1 + int(c.actual.get("INPUT", False)),
            alc,
            p0,
        )
        digital = self.trip.step(0.5, drive > 0, True, drive, swr)
        rail = self.supply.step(float(supply))
        inhibit = self.trip.inhibit or pins != 3
        if rf1 or inhibit or not supply:
            self.released_at = None
        elif self.released_at is None:
            self.released_at = t
        enabled = (
            self.released_at is not None and t - self.released_at >= spec.recovery_ms
        )
        pa_in = drive if c.actual.get("KIN") else 0.0
        pa = self.tail.step(
            min(pa_in * spec.gain, spec.ceiling) * rail if enabled else 0.0
        )
        # A passive branch remains possible even with the bias withdrawn.
        if not enabled:
            pa = max(pa, pa_in * spec.off_ratio)
        bypass = drive - pa_in
        filtered = pa * spec.filter_loss
        if spec.decoder and not c.bits("F", 7):
            filtered = 0.0
        meter = filtered if c.k_out else bypass
        tuner = meter if spec.shunt == "insert" else 0.0
        antenna = meter if spec.shunt != "open" else 0.0

        # Conservative incident envelope at the filter, not its passband response.
        def power(k):
            if k in ("KIN", "INPUT"):
                return drive
            if k == "K_OUT":
                return max(filtered, bypass)
            if k.startswith("F"):
                return pa
            return antenna if k.startswith("ANT") else tuner

        self.monitor.sample(t, c, power)
        self.state = dict(
            drive=drive,
            pa_input=pa_in,
            pa=pa,
            filtered=filtered,
            bypass=bypass,
            meter=meter,
            atu=tuner,
            antenna=antenna,
            rail=rail,
            analog=self.trip.inhibit,
            observed=pins != 3,
            conditioned=bool(digital),
            bias=enabled,
            alc=self.radio.volts,
        )
        return self.state


def predict(r, spec=Fixture(), stimulus="steady"):
    path = PathModel(replace(spec, decoder=r["build"].endswith("pk1")))
    # Start settled in keyed TX before the two frequency changes.
    row = r["phases"][2]["edges"][0]
    for _ in range(200):
        path.step(row)
    path.monitor.events.clear()
    results = []
    for p in r["phases"][2:4]:
        edges = iter(p["edges"])
        row = next(edges)
        nxt = next(edges, None)
        origin = path.now
        n = len(path.monitor.events)
        duration = 800 if p["khz"] == 7140 or r["case"] == "control" else 1900
        for j in range(2 * duration):
            ms = j / 2
            while nxt and nxt[0] <= ms:
                row = nxt
                nxt = next(edges, None)
            gap = stimulus == "gap" and 60 <= ms < 180
            path.step(
                row, not gap, 3 if stimulus == "mismatch" and 50 <= ms < 100 else 1
            )
        for event in path.monitor.events[n:]:
            results.append(
                dict(
                    id=r["id"],
                    build=r["build"],
                    case=r["case"],
                    stimulus=stimulus,
                    khz=p["khz"],
                    cable=spec.cable,
                    requested_drive=spec.drive,
                    **{
                        k: (
                            v - origin
                            if v is not None and k in ("ms", "settled", "first_overlap")
                            else v
                        )
                        for k, v in event.items()
                    },
                )
            )
    return results

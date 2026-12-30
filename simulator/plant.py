"""Synthetic RF and selectable heat model. No host hardware."""

from antenna_detector import family, stimulus
from analog_rf import AnalogRF
from feedback import Fans, Loads, demands
from rf_layout import reference
from math import pi, exp, sqrt, isfinite
from dataclasses import dataclass


def network(khz, z, l, c, side):
    if not (0 <= l <= 127 and 0 <= c <= 1023 and z.real > 0 and khz > 0):
        raise ValueError("Invalid L/C, load or frequency")
    w = 2 * pi * khz * 1000
    xl = 1j * w * l * 0.05e-6
    yc = (
        1j
        * w
        * sum(
            x
            for i, x in enumerate([2.5, 5, 10, 20, 40, 80, 164, 328, 660, 1320])
            if c >> i & 1
        )
        * 1e-12
    )
    return xl + 1 / (1 / z + yc) if side else 1 / (1 / (z + xl) + yc)


def gamma(z):
    return abs((z - 50) / (z + 50))


def swr(z):
    g = gamma(z)
    return (1 + g) / (1 - g) if g < 1 else float("inf")


def counts(z, watts):
    f = min(1023, round(50 * sqrt(watts)))
    return f, round(f * gamma(z))


def codes(m, base=None):
    if base is None:
        base = getattr(m, "rf", reference)["lc"]
    b = m.c.u.mem_read(base, 9)
    return b[2], int.from_bytes(b[6:8], "little"), b[8]


@dataclass
class Drive:
    port: int
    khz: int
    power: float
    gain: float
    enabled: bool = False

    def __post_init__(self):
        if not (
            self.port in (1, 2)
            and 1000 <= self.khz <= 60000
            and 0 <= self.power <= 400
            and 0 <= self.gain <= 40
        ):
            raise ValueError("Select IN1/2, 1000-60000 kHz, 0-400 W and 0-40 dB")

    def output(self, r, tx, operate, valid, route):
        if not self.enabled or not self.power:
            return 0, "RF muted"
        if r.ptt != self.port:
            return 0, "Waiting for matching PTT"
        if not tx or route[0] != self.port:
            return 0, "Waiting for firmware TX / input"
        if not valid:
            return 0, "No usable load sample"
        w = self.power * (10 ** (getattr(r.board, "gain_db", self.gain) / 10) if operate else 1)
        return min(400, w), (
            "Limited to 400 W"
            if w > 400
            else "OPERATE"
            if operate
            else "Standby pass-through"
        )


@dataclass
class Plant:
    khz: float = 7100
    resistance: float = 100
    reactance: float = 0
    watts: float = 25
    ambient: float = 23
    speed: float = 1
    flip: bool = False
    calibrated: bool = False

    def __post_init__(self):
        for x, lo, hi in [
            (self.khz, 1, 100000),
            (self.resistance, 0.1, 10000),
            (self.reactance, -10000, 10000),
            (self.watts, 0, 400),
            (self.ambient, 0, 60),
            (self.speed, 1, 100),
        ]:
            if not isfinite(x) or not lo <= x <= hi:
                raise ValueError(f"{x} outside {lo}â€“{hi}")
        self.temp = self.ambient
        self.load = complex(self.resistance, self.reactance)
        self.z = self.load
        self.lc = (0, 0, 0)
        self.cooling = 0
        self.detector = None
        self.bias_loop = None
        self.fans = None
        self.loads = Loads()
        self.drive = None
        self.radio = None
        self.forward = 0
        self.state = "Idle"

    # A None junction preserves the published single-node fixture and old saves.
    junction: float | None = None
    airflow: float = 1.0
    variable_pa: bool = False
    ramp_drive: bool = False
    response_mode: str = "ideal"
    bridge_response: object = None
    bridge_transient: bool = True
    foldback: object = None

    def rf_response(self, mode):
        """Stock web fixture only. Select before keying the transmitter."""
        from detector import Detector
        from foldback import Foldback
        if mode not in ("ideal","response","detector","foldback","combined","strong"):
            raise ValueError("Unknown detector or exciter profile")
        self.response_mode = mode
        self.bridge_response = None
        self.foldback = None
        if mode == "response":
            self.bridge_response = Detector(sigma=0,ripple=0)
        if mode in ("detector","combined","strong"):
            self.bridge_response = Detector()
        if mode in ("foldback","combined","strong"):
            self.foldback = Foldback(5/3 if mode=="strong" else 2)

    def environment(self, two, ambient, airflow):
        if type(two) is not bool or not 0<=ambient<=60 or not 0<=airflow<=2:
            raise ValueError("Invalid thermal fixture")
        if two and self.junction is None:
            self.junction=self.temp
        elif not two and self.junction is not None:
            self.temp=(40*self.junction+460*self.temp)/500
            self.junction=None
        self.ambient,self.airflow=ambient,airflow

    def heat(self, dt, loss, cooling):
        g = 2 + 10 * cooling * self.airflow
        if self.junction is None:
            eq = self.ambient + loss / g
            self.temp = eq + (self.temp - eq) * exp(-g * dt * self.speed / 500)
            return
        # Backward Euler solution for two coupled thermal masses. Heat is
        # generated at the PA junction. Only the sink exchanges with ambient.
        # Illustrative parameters in J/K and W/K, no hardware calibration.
        step=dt*self.speed
        link=32*step
        air=g*step
        sink=(460*self.temp+air*self.ambient)
        die=40*self.junction+step*loss
        den=40*(460+air)+link*(500+air)
        self.temp=((40+link)*sink+link*die)/den
        self.junction=((460+air+link)*die+link*sink)/den

    def update(self, r):
        m, p = r.m, r.p
        valid = self.loads.select(r, self)
        l, c, s = codes(m)
        layout = getattr(m, "rf", reference)
        bypass = bool(m.c.get(layout["bypass"]) & 255)
        contacts = r.board.contacts
        if contacts is None:
            # The web fixture models the ATU contacts without changing antenna
            # routing or the separate filter and bias models.
            contacts = getattr(self, "tuner_contacts", None)
            if contacts is not None:
                contacts.update(r.time, m.i2c, r.board.filters)
        if contacts is not None:
            l, c, s = contacts.network
            # K_OUT also changes in standby. Keep the firmware bypass decision.
            if s is None:
                # Neither or both side outputs. No verified transfer function.
                valid = valid and bypass
                s = 0
        if r.board.stuck is not None:
            l, c, s = r.board.stuck
        self.lc = l, c, s
        self.z = (
            getattr(self, "network", network)(self.khz, self.load, l, c, bool(s) ^ self.flip)
            if l <= 127 and c <= 1023 and s <= 1 and not bypass
            else self.load
        )
        tx = bool(m.c.get(layout["tx"]) & 255)
        operate = bool(m.c.get(layout["op"]) & 255)
        watts = self.watts if tx and valid else 0
        if self.drive:
            watts, self.state = self.drive.output(
                r, tx, operate, valid, self.loads.route
            )
        actual = self.drive.power if self.drive else 0
        if self.foldback is not None and self.drive:
            # In standby the exciter sees the inserted tuner input. In Operate
            # the PA decouples that load from the radio.
            active = bool(watts and not operate)
            actual = self.foldback.step(actual, gamma(self.z) if active else 0.,
                                        r.delta/36000, active)
            if active:
                watts = actual
        envelope = self.detector if isinstance(self.detector, AnalogRF) else None
        exciter_on = bool(watts and self.drive)
        front = getattr(r.board, "front", None)
        if front and self.drive:
            keyed = self.drive.enabled and r.ptt == self.drive.port == self.loads.route[0]
            actual = front.sample(r.delta/36000, actual if keyed else 0,
                                  self.drive.port, m, operate)
            if exciter_on:
                watts = front.output(r.board.gain_db, r.board.power_index) if operate else actual
                if operate:
                    self.state = "OPERATE"
        elif self.radio and self.drive:
            actual = self.radio.step(
                r.delta / 36000,
                actual if watts else 0,
                self.drive.port,
                m.lines.get(6, 3),
                m.pots[0],
                envelope.input.volts if envelope else None,
            )
            m.adc[4] = self.radio.sample()
            watts = min(400, actual * (10 ** (getattr(r.board, "gain_db", self.drive.gain) / 10) if operate else 1))
        if (
            operate
            and self.drive
            and watts
            and r.board.gains
            and r.board.power_index in (0, 1, 2)
        ):
            watts = min(400, actual * 10 ** (r.board.gains[r.board.power_index] / 10))
        watts = r.board.power(watts, operate, tx)
        if operate and not r.board.vout:
            self.state = "PA rail off"
        elif r.board.alc:
            self.state = "Current limit"
        trips = set()
        if r.board.analog:
            detector = r.board.comparators
            previous = detector.inhibit
            # A bias cut does not turn off the exciter. Preserve the stimulus
            # during pin qualification while the external drive persists.
            active = exciter_on and actual if r.board.pa_model else watts
            sensing = bool(self.drive and tx and active)
            loop = self.bias_loop
            if loop is not None and operate:
                # Filter gain downstream of the rail limit. U28 remains on
                # the input side even after the PA output has collapsed.
                before = watts
                drive_on = bool(self.drive and self.drive.enabled and
                                r.ptt == self.drive.port == self.loads.route[0])
                watts = loop.step(r.delta/36000, detector, actual if drive_on else 0,
                                  before, swr(self.z), not bool(m.lines.get(5, 2) & 2))
                trips = detector.pins.copy()
                if before:
                    r.board.amps *= watts / before
            elif front:
                trips = front.protect(r.delta/36000, operate, detector)
            else:
                trips = detector.step(r.delta / 36000, sensing,
                                      operate, actual, swr(self.z))
            if previous != detector.inhibit:
                r.board.record("Analog bias inhibit " + str(detector.inhibit))
            if loop is not None and not operate:
                loop.reset()
            if loop is not None and detector.inhibit and operate:
                self.state = "Bias inhibited"
            elif detector.inhibit and operate:
                watts = 0
                self.state = "Bias inhibited"
                r.board.amps = 0
                if r.board.pa_model:
                    r.board.pa_model.draw(r.board, 0)
        if trips != r.board.trip:
            r.board.record("Comparator " + str(sorted(trips)))
        r.board.trip = trips
        self.forward = watts
        detector = getattr(self, "detector", None)
        if envelope:
            values = envelope.step(watts, gamma(self.z), gamma(self.load),
                                   actual if exciter_on else 0, r.delta / 36000)
            m.adc[:5] = values[:5]
            m.adc[8] = values[5]
        else:
            m.adc[0], m.adc[1] = (counts(self.z, watts) if detector is None else
                                 detector.sample(watts, gamma(self.z), r.delta / 36000))
            if self.calibrated:
                from power_pickoff import build_for, sample
                if detector is not None:
                    raise ValueError("Select either the reference pickoff or a custom detector")
                name = build_for(m.spec["sha"])
                f, self.reference_dw, self.clipped = sample(name, watts, operate, self.temp)
                # Preserve the legacy voltage ratio on the reverse channel.
                m.adc[0], m.adc[1] = f, round(f * gamma(self.z))
            f, rho = counts(self.load, watts)
            if front and self.calibrated:
                # Match the stock 40 m inverse pickoff on both bridges.
                # stimulus() below still applies the antenna-specific trims.
                f=m.adc[0]
                front.detectors(m,f,gamma(self.z),gamma(self.load),r.delta/36000)
                if getattr(self, "bridge_trim", False):
                    # Synthesize one shared reverse envelope. Both CPU1 paths
                    # still sample the same ADC, with their own scaling.
                    from web_rf import pa_forward_gain
                    series = m.c.get(0x3CC) & 255 if name == "29_04_25_A_T.pk4" else 0
                    scaled = f * pa_forward_gain(name, operate, series) // 100
                    target = scaled * gamma(self.z)
                    reverse = round(target)
                    m.adc[1] = min(1023, reverse)
                    self.clipped = self.clipped or reverse > 1023
                    if self.bridge_response is not None and (f or self.bridge_response.f > .01 or self.bridge_response.r > .01):
                        m.adc[:2] = self.bridge_response.envelopes(
                            f, target, r.delta/36000, transient=self.bridge_transient)
                front.clipped=self.clipped
            if getattr(self, "legacy_antenna", False):
                m.adc[2], m.adc[3] = f, round(rho / (1.08 if operate else 1.11))
            else:
                model = family(getattr(m, "spec", {}).get("sha"))
                series = m.c.get(0x3CC) & 255 if model in ("taurus", "april25") else 0
                m.adc[2], m.adc[3] = stimulus(model, series, operate, f, gamma(self.load), m.adc[0])
        pwm = getattr(r.board, "pwm", False)
        if self.fans:
            self.cooling = self.fans.step(
                p, r.delta / 36000000, self.temp, self.speed, pwm
            )
        else:
            self.cooling = sum(demands(p, pwm)) / 2
        loss=watts * (1 / r.board.eff - 1)
        if self.variable_pa and front and not r.board.pa_model and not r.board.supply and operate and r.board.pa:
            r.board.amps,loss=front.consumption(watts,r.board.vout)
        self.heat(
            r.delta / 36000000,
            4 + (operate and r.board.pa) * (12 + loss),
            self.cooling,
        )
        m.adc[5] = min(
            1023, round((self.fans.sensor if self.fans else self.temp) / 0.322)
        )
        r.board.inject(self)
        if front and not r.board.pa_model and not r.board.supply:
            from pa_supply import profiles, current_code, sample10
            info=profiles()[m.spec["sha"]]
            p.adc[2]=sample10(current_code(info,r.board.amps))

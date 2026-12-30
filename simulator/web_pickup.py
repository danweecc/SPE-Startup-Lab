"""Offline exciter and independently faultable inputs for the paired AUTO web bench."""

from math import exp, sqrt
from radio_frames import frame


class Pickup:
    def __init__(self):
        self.settings = dict(
            delay=12.0,
            decay=3.0,
            residual=0.0,
            ignore=False,
            an4=True,
            counter=True,
            peak=False,
            disconnected=False,
            shared_loss=False,
        )
        self.next_cat = 0
        self.external = set()
        self.stop()

    def stop(self):
        self.start = self.muted = self.quiet = self.edge = None
        self.tail = self.actual = self.edge_power = self.notice = 0
        self.started = False
        self.counter_khz = self.adc = self.permit = 0

    def cut(self):
        # Keep the timing trace until the next transmission.
        self.started = False
        self.actual = self.tail = 0.0

    def prepare(self, rig):
        self.stop()
        self.next_cat = 0
        self.contacts = rig.g.contacts()

    def step(self, rig, port):
        g, d = rig.g, rig.plant.drive
        now = rig.time
        # The default AUTO fixture has Icom on both CAT inputs. Use the
        # UART path, leaving the guest's settings and frequency cache alone.
        if now >= self.next_cat:
            msg = frame(dict(radio="ICOM", model_code=""), int(d.khz))
            for channel in (0, 1):
                if channel not in self.external and not rig.p.rx[channel]:
                    rig.p.rx[channel].extend(msg)
            self.next_cat = now + 100
        requested = d.enabled and d.port == port and rig.ptt == port
        permitted = (rig.p.lines[1] >> 14 & 3) == port
        if (
            self.started
            and self.start is None
            and (not requested or (self.operating and not permitted))
        ):
            self.start = now
            self.tail = self.actual
        if self.start is not None and self.muted is None and not permitted:
            self.muted = now
        if self.start is None:
            if not requested:
                return 0.0
            if not self.started:
                # Start on the gate boundary to avoid a truncated first count.
                if not g.divider.reset:
                    return 0.0
                self.started = True
                self.operating = bool(g.get(960))
            return d.power
        if not self.started:
            return 0.0
        cfg = self.settings
        if cfg["ignore"] or self.muted is None:
            return self.tail
        t = now - self.muted - cfg["delay"]
        if t < 0:
            return self.tail
        floor = min(self.tail, cfg["residual"])
        return floor + (self.tail - floor) * (
            exp(-t / cfg["decay"]) if cfg["decay"] else 0.0
        )

    def sample(self, rig):
        g, front = rig.g, rig.board.front
        self.actual = front.actual
        # Separate hypothetical detector before the shared input sampler.
        # Quantized voltage, no access to AN4, counter flags or PTT.
        counts = min(1023, round(1023 * 1.5 * sqrt(self.actual / 50) / 3.3))
        self.permit = 0 if self.settings["disconnected"] else (2 if counts >= 2 else 4)
        rig.m.port[2] = (rig.m.port.get(2, 0) & ~6) | self.permit
        cfg = self.settings
        self.counter_khz = (
            rig.plant.drive.khz if cfg["counter"] and front.sensed >= 0.001 else 0
        )
        g.frequency_khz = self.counter_khz
        if not cfg["peak"]:
            rig.m.adc[4] = 0 if cfg["shared_loss"] else counts
        if not cfg["an4"]:
            rig.m.adc[4] = 0
        self.adc = rig.m.adc[4]
        if self.start is not None and self.quiet is None and self.actual < 0.001:
            self.quiet = rig.time
        if self.start is not None and self.actual < 1e-9:
            self.started = False

    def observe(self, rig):
        g = rig.g
        self.notice |= g.get(928)
        if (
            self.start is not None
            and self.edge is None
            and g.contacts() != self.contacts
        ):
            self.edge = rig.time
            self.edge_power = self.actual
        self.contacts = g.contacts()

    def status(self, rig):
        def elapsed(t):
            return None if t is None or self.start is None else round(t - self.start, 2)

        return dict(
            settings=self.settings.copy(),
            watts=round(self.actual, 6),
            counter=self.counter_khz,
            permit=self.permit,
            ra14_low=not bool(rig.m.port.get(0, 0) & 0x4000),
            analog_inhibit=rig.board.comparators.inhibit,
            adc=self.adc,
            notice=rig.g.get(928),
            seen=self.notice,
            active=self.started and self.start is not None,
            inhibit=elapsed(self.muted),
            quiet=elapsed(self.quiet),
            command=elapsed(self.edge),
            commandW=round(self.edge_power, 6),
            contacts=rig.g.contacts(),
            mask=rig.p.lines[1] >> 14 & 3,
        )

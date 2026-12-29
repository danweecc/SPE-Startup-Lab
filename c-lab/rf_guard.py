"""Synthetic radio with optional independent mute acknowledgement."""

from radio_alc import RadioALC


class Exciter:
    def __init__(self, mode="confirmed", delay=8, drive=8):
        if mode not in (
            "confirmed",
            "missing",
            "false_ack",
            "alc",
            "slow",
            "open",
            "lost",
            "late_drive",
        ):
            raise ValueError(mode)
        self.mode = mode
        self.delay = delay
        self.requested = drive
        self.ack = False
        self.elapsed = 0
        self.radio = RadioALC(
            {"open": "Open cable", "slow": "Slow radio"}.get(mode, "Connected")
        )

    def step(self, phase, keyed):
        self.elapsed = self.elapsed + 0.5 if phase else 0
        self.ack = bool(
            phase
            and self.elapsed >= self.delay
            and self.mode in ("confirmed", "false_ack", "lost", "late_drive")
        )
        if self.mode == "lost" and phase == 3:
            self.ack = False
        if not keyed:
            return 0
        if self.mode in ("alc", "slow", "open"):
            return self.radio.step(0.5, self.requested, 1, 2, 0 if phase else 51)
        if self.mode == "late_drive" and phase == 3:
            return self.requested
        return 0 if self.ack and self.mode != "false_ack" else self.requested


class DelayedRadio(Exciter):
    """Synthetic CAT mute transport. No assumption that a real rig supports it."""
    def __init__(self, baud=9600, processing_ms=8, drop_reply=False,
                 tail_ms=1.5, drive=8):
        if baud <= 0 or processing_ms < 0 or tail_ms < 0:
            raise ValueError("invalid radio timing")
        # Eight command and four response bytes, 8N1. Ack is independent
        # of the drive envelope and must never certify local silence.
        self.mute_ms = 80000 / baud + processing_ms
        self.tail_ms = tail_ms
        self.drop_reply = drop_reply
        super().__init__("confirmed", self.mute_ms + 40000 / baud, drive)

    def step(self, phase, keyed):
        super().step(phase, keyed)
        if self.drop_reply:
            self.ack = False
        return self.requested if keyed and self.elapsed < self.mute_ms else 0


class DynamicRadio:
    """Half-millisecond adapter for the supervised WATCH fixture."""
    def __init__(self,**options):
        from radio_alc import Transceiver
        self.model=Transceiver(**options)
        self.ack=False

    def step(self,phase,keyed):
        result=self.model.step(.5,8 if keyed else 0,bool(phase),rg=2,p0=51)
        self.ack=self.model.ack
        return result


RADIOS={
    'tracked':dict(acknowledge=True),
    'delayed':dict(acknowledge=True,inhibit_ms=75,fall_ms=2),
    'pin_only':dict(),
    'leak':dict(acknowledge=True,residual_w=.02),
    'ignores':dict(ignore=True,alc_ms=15),
}


def scenario(name):
    if name in RADIOS:return DynamicRadio(**RADIOS[name])
    if name == "cat":
        return DelayedRadio()
    if name == "cat_slow":
        return DelayedRadio(1200, processing_ms=20)
    if name == "cat_drop":
        return DelayedRadio(drop_reply=True)
    if name == "long_tail":
        return DelayedRadio(tail_ms=50)
    return Exciter(name)

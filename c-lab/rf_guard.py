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

"""Offline reference for stable type 23 decisions. Never drives a peripheral."""

from dataclasses import dataclass


def hold_ms(temp):
    return (30000, 60000, 120000, 180000, 240000, 300000, 360000)[
        sum(temp >= k for k in (30, 35, 40, 45, 50, 60))
    ]


@dataclass
class PeerRequest:
    build: str
    rf0: int | None = None
    keyed: bool = False
    remaining: float = 0

    def update(self, code, level, temperature, ptt, elapsed=0):
        """Apply a decoded command, then advance simulated milliseconds."""
        if (
            code not in range(4)
            or level not in range(4)
            or elapsed < 0
            or not 0 <= temperature <= 255
        ):
            raise ValueError("invalid control field")
        was_timing = self.remaining > 0
        enabled = code & 1
        two = self.build.endswith(".pk1")
        june = self.build == "08_06_26_A.pk1"
        if not two or not code & 2:
            self.rf0 = enabled if two else 1 - enabled
            self.remaining = 0
        elif ptt and enabled:
            self.rf0 = 1
            self.remaining = 0
        elif self.keyed and not ptt and self.rf0:
            self.remaining = (
                hold_ms(temperature)
                if june
                else (0 if self.build == "17_05_11_A.pk1" else 250)
            )
        if two and code & 2 and not ptt:
            if self.remaining:
                floor = 0.5 if june and temperature >= 40 else 0
                self.remaining = max(floor, self.remaining - elapsed)
            # June can retain an inherited high without a new PTT edge.
            if not self.remaining and (
                not june or self.keyed or self.rf0 is None or was_timing
            ):
                self.rf0 = 0

        self.keyed = bool(ptt)
        return self.rf0, (3, 1, 0, 2)[level] if two else 0


@dataclass(frozen=True)
class Signals:
    rail_requested: bool
    bias_requested: bool
    ra7: int | None
    rf_quiet: bool | None


def signals(board, two, detectors=None, threshold=0):
    """Read independent simulated RF measurements. Missing data stays unknown."""
    m, p = board.r.m, board.r.p
    request = 5 in p.lines and bool(p.lines[5] & 1) == two
    bias = 5 in m.lines and not bool(m.lines[5] & 2)
    ra7 = m.lines[0] >> 7 & 1 if 0 in m.lines else None
    quiet = None
    if detectors is not None:
        import math

        drive, forward = detectors
        if not all(math.isfinite(x) and x >= 0 for x in (drive, forward, threshold)):
            raise ValueError("invalid virtual RF samples")
        quiet = max(drive, forward) <= threshold
    return Signals(request, bias, ra7, quiet)

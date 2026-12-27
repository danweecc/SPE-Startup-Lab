"""Virtual counter plant and readout. The fit runs entirely in CPU1."""

from random import Random


class Clock:
    def __init__(self, offset=0, slope=0, jitter=0, seed=37):
        for value, limit in ((offset, 1000), (slope, 2), (jitter, 20)):
            if type(value) not in (int, float) or not -limit <= value <= limit:
                raise ValueError("Invalid clock settings")
        if jitter < 0:
            raise ValueError("Invalid jitter")
        self.offset, self.slope, self.jitter = offset, slope, jitter
        self.rng = Random(seed)
        self.phase = self.rng.random()
        self.last = None

    def edges(self, khz, step, temp, keyed):
        # Continuous phase during each burst, unrelated initial RF phase.
        if self.last != (khz, keyed):
            self.phase = self.rng.random()
            self.last = (khz, keyed)
        ppm = self.offset + self.slope * (temp - 25) + self.rng.gauss(0, self.jitter)
        count = self.phase + khz / step * (1 + ppm * 1e-6)
        self.phase = count - int(count)
        return int(count)


def read(r):
    flags, counts, value = (r.get(i) for i in (173, 174, 175))
    policy = flags & 3
    reason = flags >> 8 & 255
    n = counts & 255
    ready = bool(flags & 8)
    lo = (value & 65535) - 20
    hi = (value >> 16) - 20
    estimate = (value & 65535) - 2048
    messages = (
        "Collection off",
        "Waiting for PTT",
        "Waiting for fresh CAT frequency and mode",
        "Recorded transmission",
        "Rejected: missing mode, frequency or stable gates",
        "Rejected: outside range",
        "Rejected: unstable signal",
        "Rejected: unsuitable mode",
        "Stopped on input, mode or protection change",
        "Session full",
    )
    last = messages[reason] if reason < len(messages) else "Unavailable"
    if reason == 2 and flags >> 16:
        last = f"Stable gates: {flags >> 16}"
    return dict(
        running=bool(policy and n < 64),
        input=1 + ((flags >> 2) & 1) if policy else None,
        accepted=n,
        rejected=counts >> 8 & 65535,
        groups=counts >> 24,
        last=last,
        statistical=policy == 2,
        ppm=estimate if policy == 2 and n else None,
        margin=value >> 16 if policy == 2 and n >= 12 else None,
        fine=estimate if ready and policy == 2 else None,
        candidates=list(range(lo, hi + 1)) if policy == 1 else [],
        suggestion=lo if ready and policy == 1 else None,
    )

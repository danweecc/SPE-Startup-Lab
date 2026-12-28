"""Optional framed SPI2 transaction model for original application rigs."""
from continuous import IO


class FramedLink:
    """One CPU2 word per attempt, full duplex. No partial word publication.

    Assume the next pulse starts a fresh word and reject extra sync edges.
    A missing sync conservatively drops both directions. The electrical MISO
    value with no responding slave is unknown.
    """

    def __init__(self):
        self.action = None
        self.prefix = None
        self.dropped = 0
        self.accepted = 0
        self.relocks = 0
        self.awaiting = False
        self.last = None
        self.edges = 0
        self.early_pulses = 0

    def inject(self, fault):
        if fault not in ("missing", "early", "truncated") or self.action:
            raise ValueError("Expected one pending frame fault")
        self.action = fault

    def accept(self, main, peer, a, b, link):
        if not link:
            return False
        left, right = (x.c.get(IO + 0x5a00) for x in (main, peer))
        if not (left & right & 0x8000):
            return False
        if (left, right) != (0xc0008a00, 0x80008a20):
            raise ValueError("Expected stock framed SPI2 roles")
        fault, self.action = self.action, None
        if fault:
            self.dropped += 1
            self.awaiting = True
            if fault == "missing":
                self.prefix = None
                self.edges = 0
            elif fault == "early":
                # A second pulse after 16 clocks leaves only a trailing
                # half-word before the next regularly scheduled pulse.
                self.early_pulses += 1
                self.prefix = (a & 65535, b & 65535)
                self.edges = 16
            else:
                self.prefix = (a >> 16, b >> 16)
                self.edges = 16
            return False
        if self.awaiting:
            self.relocks += 1
        self.prefix = None
        self.awaiting = False
        self.edges = 32
        self.last = (a, b)
        self.accepted += 1
        return True

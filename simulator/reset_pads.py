"""PIC32MX360F512L PORTB/F reset observer, independent of logical LAT shadows."""
from dataclasses import dataclass, field


def alias(old, offset, value):
    return (value, old & ~value, old | value, old ^ value)[(offset >> 2) & 3] & 65535


@dataclass
class Pads:
    tris: int
    latch: int = 0
    known: int = 0
    odc: int = 0
    digital: int = 0xffff
    events: list = field(default_factory=list)

    def level(self, mask):
        if self.tris & mask:
            return "Z"
        if not self.known & mask:
            return "X"
        if self.latch & mask:
            return "Z" if self.odc & mask else "H"
        return "L"

    def write(self, offset, value, mask, pc):
        before = self.level(mask)
        group = offset & ~15
        if group == 0:
            self.tris = alias(self.tris, offset, value)
        elif group in (16, 32):
            self.latch = alias(self.latch, offset, value)
            if offset % 16 == 0:
                self.known = 65535
            elif offset % 16 != 12:
                self.known |= value & 65535
        elif group == 48:
            self.odc = alias(self.odc, offset, value)
        if len(self.events) < 32 and (before != self.level(mask) or not self.events):
            self.events.append((pc, offset, value, self.level(mask)))


class ResetPads:
    def __init__(self):
        self.f = Pads(0x313f)
        self.b = Pads(0xffff, digital=0)

    def write(self, k, v, pc):
        if 0x86140 <= k < 0x86180:
            self.f.write(k - 0x86140, v, 2, pc)
        elif 0x86040 <= k < 0x86080:
            self.b.write(k - 0x86040, v, 0x4000, pc)
        elif 0x9060 <= k < 0x9070:
            self.b.digital = alias(self.b.digital, k, v)

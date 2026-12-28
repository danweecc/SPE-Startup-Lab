"""PIC32MX reset SFR subset for the two replacement guests only."""


class ResetRead(Exception):
    """End this CPU's instruction stream at the RSWRST read."""


class ResetController:
    def __init__(self):
        self.unlock = 0
        self.armed = self.triggered = False
        self.events = []

    def access(self, offset, read, value):
        if offset == 0xf230 and not read:
            self.unlock = (1 if value == 0xaa996655 else
                           2 if value == 0x556699aa and self.unlock == 1 else 0)
            self.events.append("KEY" + str(self.unlock))
        elif not read and self.unlock == 2:
            if offset == 0xf610 or (offset == 0xf618 and value & 1):
                self.armed = bool(value & 1)
                self.events.append("ARM" if self.armed else "CLEAR")
            elif offset == 0xf614 and value & 1:
                self.armed = False
        elif read and offset == 0xf610 and self.armed:
            self.events.append("READ")
            self.triggered = True
            raise ResetRead


class FinalFrame:
    """Only the final CPU2 echo. PBCLK and Count are both 36 MHz here."""
    busy = False
    ticks = 0

    def start(self, chip, word):
        from continuous import IO
        if self.busy:
            raise RuntimeError("Overlapping final SPI2 frames")
        if (chip.c.get(IO+0x5a00)!=0x80008a20 or
                chip.partner.c.get(IO+0x5a00)!=0xc0008a00):
            raise RuntimeError("Unexpected framed SPI2 configuration")
        self.word = word
        self.receiver = chip.partner
        self.busy = True
        # One lead clock plus 32 data clocks. No credit for a partial word.
        self.ticks = self.remaining = 33*2*(chip.c.get(IO+0x5a30)+1)

    def advance(self, ticks, stuck):
        if self.busy and not stuck:
            self.remaining -= ticks
            if self.remaining<=0:
                self.receiver.spi.append(self.word)
                self.busy = False

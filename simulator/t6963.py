"""Opt-in T6963-compatible timing and six-dot panel for Startup Lab.

Time is in ns. One machine cycle per accepted command or operand is a
throughput model, not a characterization of a particular LCD module.
"""

from collections import Counter


class LCD:
    def __init__(self, osc=2457600, ram_kib=8, pbclk=36000000, memory=None):
        if (
            ram_kib not in (4, 8, 16, 32, 64)
            or not 400000 <= osc <= 5500000
            or pbclk <= 0
        ):
            raise ValueError("Invalid clock or RAM")
        self.ram = memory if memory is not None else bytearray(65536)
        self.mask = ram_kib * 1024 - 1
        self.osc = osc
        self.cycle = (16000000000 + osc - 1) // osc
        # ADRMUX=01. Estimate 2B+M+E+2 from Microchip DS61128E
        # figures 13-18 / 13-20, including multiplexed address overhead.
        self.rd = (18000000000 + pbclk - 1) // pbclk  # B4, M5, E3
        self.wr = (19000000000 + pbclk - 1) // pbclk  # B4, M5, E4
        self.now = self.ready = self.polls = self.busy = self.early = self.accepted = (
            self.stores
        ) = 0
        self.auto = self.auto_read = self.stuck = False
        self.read_latch = None
        self.ptr = 0
        self.args = []
        self.cmd = Counter()
        self.reg = {0x40: 3200, 0x41: 40, 0x42: 0, 0x43: 40, 0x22: 3, 0x21: 0}
        self.mode, self.display = 0x84, 0x90

    def status(self):
        self.polls += 1
        ready = not self.stuck and self.now >= self.ready
        self.now += self.rd
        self.busy += int(not ready)
        return (8 if self.auto else 4 if self.auto_read else 3) if ready else 0

    def read_data(self):
        at = self.now
        self.now += self.rd
        if self.stuck or at < self.ready:
            self.early += 1
            return None
        if self.auto_read:
            value = self.ram[self.ptr & self.mask]
            self.ptr = (self.ptr + 1) & 65535
        elif self.read_latch is not None:
            value, self.read_latch = self.read_latch, None
        else:
            raise ValueError("Data read without a read command")
        self.ready = at + self.cycle
        return value

    def store(self, v, inc):
        self.ram[self.ptr & self.mask] = v
        self.stores += 1
        self.ptr = (self.ptr + inc) & 65535

    def write(self, command, v):
        at = self.now
        self.now += self.wr
        if self.stuck or at < self.ready:
            self.early += 1
            return False
        self.ready = at + self.cycle
        self.accepted += 1
        if self.auto_read and (not command or v != 0xB2):
            raise ValueError("Auto Reset required")
        if not command:
            if self.auto:
                self.store(v, 1)
            else:
                self.args[:] = self.args[-1:] + [v]
            return True
        if self.auto and v != 0xB2:
            raise ValueError("Auto Reset required")
        self.cmd[v] += 1
        if v in (0x21, 0x22, 0x24, 0x40, 0x41, 0x42, 0x43):
            if len(self.args) != 2:
                raise ValueError((v, self.args))
            word = self.args[0] + 256 * self.args[1]
            if v == 0x24:
                self.ptr = word
            else:
                self.reg[v] = word
        elif v in (0xC0, 0xC2, 0xC4):
            self.store(self.args[-1], {0xC0: 1, 0xC2: -1, 0xC4: 0}[v])
        elif v in (0xC1, 0xC3, 0xC5):
            self.read_latch = self.ram[self.ptr & self.mask]
            self.ptr = (self.ptr + {0xC1: 1, 0xC3: -1, 0xC5: 0}[v]) & 65535
        elif v in (0xB0, 0xB1, 0xB2):
            self.read_latch = None
            self.auto_read = v == 0xB1
            self.auto = v == 0xB0
        elif v in (0xe0, 0xe8) and hasattr(self, "screen_command"):
            self.screen_command(v)
        elif v in (0x80, 0x81, 0x83, 0x84, 0x88, 0x89, 0x8b, 0x8c):
            self.mode = v
        elif v >> 4 == 9:
            self.display = v
        elif 0xA0 <= v <= 0xA7:
            self.reg[0xA0] = v
        elif v >> 4 == 15:
            bit = 1 << (v & 7)
            self.store(
                (self.ram[self.ptr & self.mask] & ~bit) | (bit if v & 8 else 0), 0
            )
        else:
            raise ValueError(f"Unsupported command {v:02X}")
        self.args.clear()
        return True

    def raster(self, font):
        """Return 40 six-bit groups per scan line. Attribute 5 is reverse."""
        reg = self.reg

        def get(a):
            return self.ram[a & self.mask]

        mode = self.mode & ~8
        blink_off = getattr(self, "blink_off", False)
        out = bytearray()
        for y in range(64):
            for x in range(40):
                code = get(reg[64] + (y // 8) * reg[65] + x)
                idx = 8 * code + y % 8
                t = (
                    (font[idx] if code < 128 and not self.mode & 8 else get((reg[34] & 31) * 2048 + idx))
                    if self.display & 4
                    else 0
                )
                g = (
                    get(reg[66] + (y // 8 if mode == 0x84 else y) * reg[67] + x)
                    if self.display & 8
                    else 0
                )
                if mode == 0x84:
                    attr = g & 7
                    if blink_off and g & 8:
                        attr = 0 if attr == 3 else 3
                    value = 0 if attr == 3 else t ^ (63 if attr == 5 else 0)
                elif mode == 0x81:
                    value = t ^ g
                elif mode == 0x83:
                    value = t & g
                else:
                    value = t | g
                if (self.display & 2 and reg[0x21] == ((y // 8) << 8 | x)
                        and y % 8 >= 7 - (reg.get(0xa0, 0) & 7)
                        and not (self.display & 1 and blink_off)):
                    value ^= 63
                out.append(value & 63)
        return bytes(out)


class SAP1024B(LCD):
    """Leader Time LT-24064A1-603 hypothesis. Oscillator and busy time are inputs."""

    def __init__(self, *, osc=2457600, ram_kib=32, busy_clocks=16, **kwargs):
        if type(busy_clocks) is not int or busy_clocks <= 0:
            raise ValueError("Invalid busy interval")
        super().__init__(osc=osc, ram_kib=ram_kib, **kwargs)
        self.cycle = (busy_clocks * 1000000000 + osc - 1) // osc
        self.screen_error = False
        self.blink_off = False  # Explicit phase, no assumed blink oscillator.
        self.shift_hz = osc / 2
        if self.shift_hz > 2750000:
            raise ValueError("Leader Time shift clock exceeds 2.75 MHz")
        # Section 6.1 budgets eight dot clocks per character, even at FS=1.
        self.nominal_frame_hz = self.shift_hz / (40 * 8 * 64)


    def status(self):
        return super().status() | (64 if self.screen_error else 0)

    def screen_command(self, command):
        # 40-column, single-scan module. Reject ambiguous copies across lines.
        from lab import font

        offset = (self.ptr - self.reg[0x42]) & 65535
        copy = command == 0xe8
        self.read_latch = None
        self.screen_error = bool(
            self.reg[0x41] != 40 or self.reg[0x43] != 40 or offset >= 2560
            or (copy and (offset % 40 or self.mode & 4))
        )
        if self.screen_error:
            return
        pixels = self.raster(font)
        if copy:
            for j in range(40):
                self.ram[(self.ptr+j) & self.mask] = pixels[offset+j]
            self.stores += 40
            self.ready += 39 * self.cycle
        else:
            self.read_latch = pixels[offset]


class Link:
    """Bind to a native stock CPU before starting its first slice."""

    def __init__(self, c, **options):
        from unicorn import UC_HOOK_MEM_READ

        if c.backend != "native" or c.now or getattr(c, "timed_lcd", None):
            raise ValueError("Attach once to a fresh native CPU1")
        self.c = c
        model = SAP1024B if options.pop("leader_time", False) else LCD
        self.lcd = model(memory=c.lcd, **options)
        c.native_lcd = False
        c.timed_lcd = self
        self.latched = 0
        self.bus_until = 0
        # Native handler supplies legacy read defaults first. Overwrite those
        # only for the LCD ports, preserving other PMP clients.
        c.u.hook_add(UC_HOOK_MEM_READ, self.read, begin=0x1F807010, end=0x1F807043)

    def reconnect(self, chip):
        # MCU-only reset. Keep the powered panel and its remaining busy interval.
        from copy import deepcopy

        link = Link(chip)
        chip.lcd[:] = self.lcd.ram
        d = link.lcd = deepcopy(self.lcd, {id(self.lcd.ram): chip.lcd})
        elapsed = max(d.now, self.c.now * 1000 // 36)
        d.ready = max(0, d.ready - elapsed)
        d.now = 0
        chip.args, chip.cmd, chip.pointer, chip.writes = d.args, d.cmd, d.ptr, d.stores

    def timestamp(self):
        c = self.c
        t = c.tracker
        # Match the Lab's 2500 foreground instructions per 0.5 ms.
        # Interrupt slices have a separate ceiling. Use Count for those.
        if t.limit == 25000:
            return c.now * 1000 // 36
        return max(0, c.now * 1000 // 36 - max(0, t.remaining) * 200)

    def read(self, u, op, a, size, v, data):
        c = self.c
        if a == 0x1F807010:
            now = self.timestamp()
            c.io_words[0x7010 // 4] = 0x2D3 | (32768 if now < self.bus_until else 0)
        elif a == 0x1F807040 and c.recent.control & 7 in (4, 5):
            now = self.timestamp()
            self.lcd.now = max(self.lcd.now, now)
            c.io_words[0x7040 // 4] = self.latched
            if c.recent.control & 1:
                self.latched = self.lcd.status()
            elif self.lcd.auto_read or self.lcd.read_latch is not None:
                value = self.lcd.read_data()
                if value is not None:
                    self.latched = value
            self.bus_until = now + self.lcd.rd

    def write(self, port, v):
        if port not in (4, 5):
            return
        d = self.lcd
        now = self.timestamp()
        d.now = max(d.now, now)
        d.write(port == 5, v & 255)
        self.bus_until = now + d.wr
        c = self.c
        c.args, c.cmd, c.pointer, c.writes = d.args, d.cmd, d.ptr, d.stores

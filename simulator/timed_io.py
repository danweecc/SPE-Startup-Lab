"""Opt-in, virtual-time fault fixtures. No host serial, GPIO or flash access."""
from collections import deque
from math import isfinite

from continuous import IO
from flash import Flash, PAGE, PF
from ic1_model import EdgeCapture


class TimedIO:
    """One selected UART, IC5 input and EEPROM bus on a Lab Device.

    Call advance before each slice. Times are external simulation milliseconds.
    UART frames complete at the next slice boundary. No sub-slice IRQ delivery.
    """
    def __init__(self, chip, start, channel=1, baud=9600, depth=8, tx_shift=False):
        if channel not in (0, 1) or baud <= 0 or not isfinite(baud) or depth < 1:
            raise ValueError("invalid UART settings")
        if chip.bench_io or chip.rx[channel]:
            raise ValueError("attach at idle")
        self.chip = chip
        self.now = self.tx_due = self.rx_due = start
        self.channel = channel
        self.base = 0x6000 + channel * 512
        self.rx = chip.rx[channel]
        self.tx = deque()
        self.wire = deque()
        self.frame = 10000 / baud
        self.depth = depth
        # First queued byte is on the wire until its frame completes.
        # The optional extra slot models UxTSR separately from the FIFO.
        self.tx_capacity = depth + int(bool(tx_shift))
        self.overrun = False
        self.lost = self.rejected = 0
        self.busy_until = self.contended_until = start
        self.nacks = self.collisions = 0
        self.blocked = False
        self.write_ms = 0
        self.dirty = False
        self.capture = EdgeCapture()
        self.reads = 0
        chip.bench_io = self

    def send(self, data):
        self.wire.extend(data)
        if len(self.wire) == len(data):
            self.rx_due = self.now + self.frame

    def irq(self, tx):
        self.chip.flag(0x81040 if self.channel else 0x81030,
                       (512 if self.channel else 1 << 27) << int(tx))

    def advance(self, now):
        if now < self.now:
            raise ValueError("time reversal")
        self.now = now
        while self.wire and self.rx_due <= now:
            byte = self.wire.popleft()
            if self.overrun or len(self.rx) >= self.depth:
                self.overrun = True
                self.lost += 1
            else:
                self.rx.append(byte)
                self.irq(False)
            self.rx_due += self.frame
        while self.tx and self.tx_due <= now:
            self.chip.tx[self.channel].append(self.tx.popleft())
            self.tx_due += self.frame
            self.irq(True)

    def edge(self, high, stamp):
        c = self.chip
        c.port[3] = (c.port.get(3, 0) & ~4096) | (4096 if high else 0)
        if c.c.get(IO + 0x2800) & 0x8007 == 0x8006:
            c.c.put(IO + 0x810, stamp & 65535)
            self.capture.edge(stamp & 65535)
            c.flag(0x81030, 1 << 21)

    def access(self, k, read, value):
        c = self.chip
        reg = k - self.base
        if reg == 16 and read:
            status = (int(bool(self.rx)) | int(self.overrun) << 1 |
                      int(not self.tx) << 8 | int(len(self.tx) >= self.tx_capacity) << 9)
            c.c.put(IO + k, status)
            return True
        if reg in (16, 20) and not read:
            if (reg == 20 and value & 2) or (reg == 16 and not value & 2):
                self.overrun = False
        if reg == 32 and not read:
            if len(self.tx) >= self.tx_capacity:
                self.rejected += 1
            else:
                if not self.tx:
                    self.tx_due = self.now + self.frame
                self.tx.append(value & 255)
            return True
        if k == 0x2800 and read:
            flags = 8 * bool(self.capture.fifo) + 16 * self.capture.overflow
            c.c.put(IO + k, (c.c.get(IO + k) & ~24) | flags)
            return True
        if k == 0x2810 and read:
            self.reads += 1
            c.c.put(IO + k, self.capture.read() or 0)
            return True
        # I2C2. NACK the entire transaction even if the busy interval
        # ends between the address byte and a later data byte.
        if k == 0x5208 and not read and value & 7:
            if value & 4:
                if self.dirty and not self.blocked:
                    self.busy_until = max(self.busy_until, self.now + self.write_ms)
                self.dirty = False
            self.blocked = False
        if k == 0x5250 and not read:
            collision = self.now < self.contended_until
            self.blocked |= collision or c.ee_absent or self.now < self.busy_until
            stat = IO + 0x5210
            c.c.put(stat, (c.c.get(stat) & ~0x8000) |
                    (0x8000 if self.blocked else 0) | (0x400 if collision else 0))
            if self.blocked:
                self.nacks += 1
                self.collisions += int(collision)
                return True
            if self.write_ms and len(c.bus[1]) >= 3 and c.bus[1][0] & 0xf1 == 0xa0:
                self.dirty = True
        if k == 0x5260 and read and self.blocked:
            c.c.put(IO + k, 255)
            return True
        return False


class RecoveryBench:
    """Two disposable program stores and watchdogs. No bootloader assumed."""
    def __init__(self, rig):
        self.rig = rig
        self.flash = [Flash(image) for image in rig.images]
        self.pending = [None, None]
        self.watch = [None, None]
        self.resets = [0, 0]

    def arm(self, i, ms):
        if ms <= 0 or not isfinite(ms):
            raise ValueError("invalid timeout")
        chip = (self.rig.m, self.rig.p)[i]
        self.watch[i] = (ms, self.rig.time + ms, chip.watchdog)

    def schedule(self, i, addr, data=None, duration=5):
        if self.pending[i] or duration <= 0 or not isfinite(duration):
            raise ValueError("busy or invalid duration")
        if addr < PF + len(self.rig.images[i]):
            raise ValueError("only virtual scratch area allowed")
        f = self.flash[i]
        size = PAGE if data is None else len(data)
        alignment = PAGE if data is None else 4
        if not size or size % 4 or addr % alignment or addr + size > PF + len(f.pf):
            raise ValueError("invalid flash range")
        payload = None if data is None else bytes(data)
        self.pending[i] = (self.rig.time + duration, addr, payload)

    def service(self):
        # Call outside the C execution context. A tie cancels the pending job.
        r = self.rig
        for i, chip in enumerate((r.m, r.p)):
            if self.watch[i]:
                period, deadline, count = self.watch[i]
                if chip.watchdog != count:
                    self.arm(i, period)
                elif r.time >= deadline:
                    self.watch[i] = self.pending[i] = None
                    r.hold_reset(i, True)
                    r.hold_reset(i, False)
                    self.resets[i] += 1
                    continue
            if self.pending[i] and r.time >= self.pending[i][0]:
                _, addr, data = self.pending[i]
                self.pending[i] = None
                if data is None:
                    self.flash[i].erase(addr)
                else:
                    self.flash[i].write(addr, data)


class Controller:
    """PIC32MX register subset for disposable simulation, times in ms."""
    def __init__(self, runtime, chip, side):
        self.runtime, self.chip, self.side = runtime, chip, side
        cfg = runtime.config[side]
        self.forced = bool(cfg & (1 << 23))
        self.on = self.forced
        self.ps = (cfg >> 16) & 31
        self.last = runtime.rig.time
        self.key = self.control = 0
        self.system_key = 0
        self.reset_armed = self.reset_requested = False
        self.pending = None
        self.flash = runtime.flash[side]
        self.addr = PF + len(self.flash.pf) - PAGE
        chip.u.mem_map(self.addr, PAGE, 1)
        chip.u.mem_write(self.addr, bytes(self.flash.pf[-PAGE:]))
        chip.controller = self

    def access(self, k, read, value):
        # Optional application software-reset model. Keep the ordinary
        # fail-stop guard unless explicitly enabled on a disposable rig.
        if getattr(self.runtime, 'software_reset', False):
            if k == 0xf230 and not read:
                self.system_key = 1 if value == 0xaa996655 else (
                    2 if value == 0x556699aa and self.system_key == 1 else 0)
                return True
            if k in (0xf610, 0xf614, 0xf618, 0xf61c):
                if read:
                    self.chip.c.put(IO + k, int(self.reset_armed) if k == 0xf610 else 0)
                    if k == 0xf610 and self.reset_armed:
                        self.reset_requested = True
                        # Rebind at the next scheduler boundary, outside Unicorn.
                elif self.system_key == 2:
                    old = int(self.reset_armed)
                    self.reset_armed = bool({0: value, 4: old & ~value,
                                             8: old | value, 12: old ^ value}[k & 15] & 1)
                return True
        if k not in (0, 4, 8, 12, 0xf400, 0xf404, 0xf408, 0xf40c, 0xf410):
            return False
        c = self.chip.c
        if read:
            state = ((int(self.on) << 15) | self.ps << 2 if not k else
                     self.control if k == 0xf400 else 0)
            c.put(IO + k, state)
            return True
        value &= 0xffffffff
        now = self.runtime.rig.time
        if k == 0xf410:
            self.key = 1 if value == 0xaa996655 else (
                2 if value == 0x556699aa and self.key == 1 else 0)
            return True
        alias = k & 15
        old = int(self.on) << 15 if k < 16 else self.control
        new = {0: value, 4: old & ~value, 8: old | value, 12: old ^ value}[alias]
        if k < 16:
            enabled = self.forced or bool(new & 32768)
            if enabled != self.on or new & 1:
                self.last = now
            if new & 1:
                self.chip.watchdog += 1
            self.on = enabled
            return True
        if self.pending:
            return True
        self.control = (new & 0x400f) | (old & 0x2000)
        unlocked = self.key == 2
        self.key = 0
        if new & 0x8000:
            op = new & 15
            addr = c.get(IO + 0xf420)
            if not unlocked or not new & 0x4000:
                self.control |= 0x2000
            elif op == 0:
                self.control &= ~0x2000
            elif ((op == 1 and self.addr <= addr <= self.addr + PAGE - 4 and addr % 4 == 0)
                  or (op == 4 and addr == self.addr)):
                word = c.get(IO + 0xf430).to_bytes(4, 'little')
                self.pending = (now + (self.runtime.erase_ms if op == 4 else
                                       self.runtime.word_ms), addr, None if op == 4 else word)
                self.control |= 0x8000
            else:
                self.control |= 0x2000
        return True

    def advance(self, now):
        if self.reset_requested:
            self.runtime.reset(self.side, cause=0x40)
            return
        if self.on and now - self.last >= 1 << self.ps:
            self.runtime.reset(self.side)
            return
        if self.pending and now >= self.pending[0]:
            _, addr, word = self.pending
            self.pending = None
            self.control &= ~0x8000
            try:
                if word is None:
                    self.flash.erase(addr)
                else:
                    self.flash.write(addr, word)
            except ValueError:
                self.control |= 0x2000
            self.chip.u.mem_write(self.addr, bytes(self.flash.pf[-PAGE:]))


class Runtime:
    """Optional Rig-wide timing. No physical devices or installed fuse assumptions."""
    def __init__(self, rig, *, config=(0, 0), baud=9600, channel=1, depth=8,
                 write_ms=5, word_ms=1, erase_ms=5, software_reset=False, tx_shift=False):
        if len(config) != 2 or any(not isinstance(x, int) or not 0 <= x <= 0xffffffff
                                   or (x >> 16) & 31 > 20 for x in config):
            raise ValueError("supply two DEVCFG1 samples with WDTPS <= 20")
        if any(not isfinite(x) or x <= 0 for x in (write_ms, word_ms, erase_ms)):
            raise ValueError("invalid operation duration")
        if channel not in (0, 1) or any(c.bench_io or c.rx[channel] for c in (rig.m, rig.p)):
            raise ValueError("requires idle UARTs")
        for c in (rig.m, rig.p):
            if any(lo < PF + 0x80000 and hi >= PF + 0x80000 - PAGE
                   for lo, hi, _ in c.u.mem_regions()):
                raise ValueError("scratch page already mapped")
        self.software_reset = software_reset
        self.rig, self.config = rig, tuple(config)
        self.write_ms, self.word_ms, self.erase_ms = write_ms, word_ms, erase_ms
        self.serial = channel, baud, depth, tx_shift
        self.resets = [0, 0]
        self.ports = [None, None]
        self.flash = [Flash(image) for image in rig.images]
        for i in (0, 1):
            self.bind(i)

    def bind(self, i):
        chip = (self.rig.m, self.rig.p)[i]
        old = self.ports[i]
        port = TimedIO(chip, self.rig.time, *self.serial)
        port.write_ms = self.write_ms
        if old:
            port.busy_until = old.busy_until
            port.contended_until = old.contended_until
        self.ports[i] = port
        Controller(self, chip, i)

    def reset(self, i, cause=16):
        self.rig.hold_reset(i, True)
        self.rig.hold_reset(i, False)
        self.resets[i] += 1
        (self.rig.m, self.rig.p)[i].flag(0xf600, cause)

    def advance(self):
        for i, chip in enumerate((self.rig.m, self.rig.p)):
            if self.rig.held_reset[i] or not self.rig.board.live:
                chip.controller.last = self.rig.time
                continue
            self.ports[i].advance(self.rig.time)
            chip.controller.advance(self.rig.time)

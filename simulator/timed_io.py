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
    def __init__(self, chip, start, channel=1, baud=9600, depth=8):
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
        self.overrun = False
        self.lost = self.rejected = 0
        self.busy_until = self.contended_until = start
        self.nacks = self.collisions = 0
        self.blocked = False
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
                      int(not self.tx) << 8 | int(len(self.tx) >= self.depth) << 9)
            c.c.put(IO + k, status)
            return True
        if reg in (16, 20) and not read:
            if (reg == 20 and value & 2) or (reg == 16 and not value & 2):
                self.overrun = False
        if reg == 32 and not read:
            if len(self.tx) >= self.depth:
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

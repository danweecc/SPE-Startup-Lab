"""Opt-in WATCH timing fixture. Time is measured in 36 MHz Count ticks."""

from collections import Counter, deque
from heapq import heappush, heappop
from unicorn import UC_MEM_READ


class Timing:
    def __init__(self, core, depth=8, spi_hz=2000000, i2c_hz=400000, adc_us=2):
        if min(depth, spi_hz, i2c_hz, adc_us) <= 0:
            raise ValueError("timing")
        self.core = core
        self.depth = depth
        self.spi = (32 * 36000000 + spi_hz - 1) // spi_hz
        self.i2c = (9 * 36000000 + i2c_hz - 1) // i2c_hz
        self.adc = int(36 * adc_us)
        self.events = []
        self.seq = 0
        self.busy = Counter()
        self.stats = Counter()
        self.out = [deque(), deque()]
        self.overrun = [False, False]
        self.frame = []
        self.conversion = None

    def rx(self, ch, b):
        m = self.core
        if self.overrun[ch] or len(m.rx[ch]) >= self.depth:
            self.overrun[ch] = True
            self.stats["rx_lost"] += 1
            return
        m.rx[ch].append(b)

    def reserve(self, bus, cost):
        start = max(self.busy[bus], self.core.now)
        self.busy[bus] = start + cost
        self.stats[bus + "_ticks"] += cost
        self.stats[bus + "_max_delay"] = max(
            self.stats[bus + "_max_delay"], start + cost - self.core.now
        )
        return start + cost

    def schedule(self, at, fn, *args):
        self.seq += 1
        heappush(self.events, (at, self.seq, fn, args))

    def advance(self, now):
        m = self.core
        while self.events and self.events[0][0] <= now:
            _, _, fn, args = heappop(self.events)
            fn(*args)
        for ch, rate in enumerate(m.dispatch.baud):
            if not rate:
                continue
            q = self.out[ch]
            for _ in range(min(m.dispatch.credit[ch], len(q))):
                m.tx[ch].append(q.popleft())
            m.dispatch.credit[ch] = self.depth - len(q)

    def io(self, u, op, a, k, value):
        m = self.core
        read = op == UC_MEM_READ
        ch = (k >> 9) & 1
        if k in (0x6010, 0x6210) and read and m.dispatch.baud[ch]:
            m.c.put(
                a,
                int(bool(m.rx[ch]))
                | (2 if self.overrun[ch] else 0)
                | (512 if len(self.out[ch]) >= self.depth else 0),
            )
            return True
        if k in (0x6014, 0x6214) and not read and value & 2:
            self.overrun[ch] = False
        if k in (0x6020, 0x6220) and not read and m.dispatch.baud[ch]:
            if len(self.out[ch]) >= self.depth:
                raise RuntimeError("TX FIFO full")
            self.out[ch].append(value & 255)
            m.dispatch.credit[ch] -= 1
            m.flag(0x81040 if ch else 0x81030, 1024 if ch else 1 << 28)
            return True
        if k == 0x5A20 and not read:
            self.schedule(self.reserve("spi", self.spi), m.partner.spi.append, value)
            return True
        if k == 0x5008 and not read and value & 1:
            self.frame = []
        if k == 0x5050 and not read:
            self.frame.append(value)
            at = self.reserve("i2c", self.i2c)
            self.schedule(at, m.i2c.write, at, self.frame.copy())
            return True
        if k == 0x5250 and not read:
            self.reserve("eeprom", self.i2c)
        if k == 0x9008 and value & 2 and not read:
            channel = (m.c.get(0x1F809040) >> 16) & 15
            self.conversion = (self.reserve("adc", self.adc), m.adc[channel])
            m.samples += 1
            return True
        if k == 0x9070 and read and self.conversion:
            at, sample = self.conversion
            self.stats["adc_wait"] += self.adc
            m.c.put(a, sample)
            self.conversion = None
            return True
        return False

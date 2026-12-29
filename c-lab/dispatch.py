"""Nested virtual interrupts for the replacement WATCH guests only."""

from collections import Counter, deque
from unicorn import UC_HOOK_CODE, UC_HOOK_BLOCK
import heapq
from continuous import BASE, IO, PC
from guest import IDLE

SOURCES = (
    (0, 1, 0),
    (5, 32, 0),
    (15, 1 << 15, 0),
    (19, 1 << 19, 0),
    (24, 3 << 27, 0),
    (27, 2, 16),
    (31, 128, 16),
    (32, 1536, 16),
)


class Dispatch:
    def __init__(self, m):
        self.m = m
        if m.autonomous:
            def idle(u,pc,size,data):
                if self.running:
                    u.emu_stop()
                self.running=True
            self.running=False
            m.u.hook_add(UC_HOOK_CODE,idle,None,BASE+IDLE,BASE+IDLE)
        self.spi_edge=None
        self.stack = []
        self.events = {}
        self.trace = deque(maxlen=128)
        self.stats = Counter()
        self.paused = False
        self.work = False
        self.limit = 32
        self.last = {}
        self.due = {}
        self.hooks = {}
        self.resume = set()
        self.clock = 0
        self.cost = Counter()
        self.sequence = 0
        self.timeline = []
        self.opening = set()
        self.retry = False
        self.profiling = False
        # A zero baud selects the existing accelerated LAB transport.
        # In timed mode each direction carries ten serial bits per octet.
        self.serial_until=0
        self.coalesced_uart=0
        self.event_uart = False  # opt-in until full peripheral trace equivalence
        self.baud = [0, 0]
        self.incoming = [deque(), deque()]
        self.rx_fraction = [0, 0]
        self.fraction = [0, 0]
        self.credit = [0, 0]
        self.last_work = m.now
        self.stalled = False
        self.watchdog = False
        self.timeout = 36000 * 5

    def profile(self):
        """Count translated MIPS block lengths, not physical CPU cycles."""
        if not self.profiling:
            self.profiling = True
            self.m.u.hook_add(UC_HOOK_BLOCK, self.block)
            self.m.u.ctl_flush_tb()

    def after(self, instructions, fn):
        """Deliver at the first block boundary at/after the target."""
        self.profile()
        self.sequence += 1
        heapq.heappush(self.timeline, (self.clock + instructions, self.sequence, fn))

    def block(self, u, pc, size, data):
        if self.timeline and self.timeline[0][0] <= self.clock:

            def deliver():
                while self.timeline and self.timeline[0][0] <= self.clock:
                    at, _, fn = heapq.heappop(self.timeline)
                    self.stats["max_skid"] = max(
                        self.stats["max_skid"], self.clock - at
                    )
                    fn()

            self.paused = deliver
            u.emu_stop()
        else:
            self.clock += size // 4
            self.cost[self.stack[-1] if self.stack else "foreground"] += size // 4

    def prologues(self, buf):
        from guest import special_instructions

        for off, op in special_instructions(bytes(buf)):
            if (
                op == "mtc0"
                and (int.from_bytes(buf[off : off + 4], "little") >> 11) & 31 == 12
            ):
                self.opening.add(BASE + off + 4)

    def hook(self, pc):
        if pc not in self.hooks:
            u = self.m.u
            self.hooks[pc] = u.hook_add(UC_HOOK_CODE, self.boundary, None, pc, pc)
            u.ctl_flush_tb()

    def at(self, pc, fn):
        """Queue one input per visit. Use instruction boundaries outside delay slots."""
        self.hook(pc)
        self.events.setdefault(pc, deque()).append(fn)

    def monitor(self, pc, name, period):
        self.hook(pc)
        self.due[pc] = (name, period)
        self.last[name] = self.m.now

    def boundary(self, u, pc, size, data):
        site = (pc, tuple(self.stack))
        resumed = site in self.resume
        self.resume.discard(site)
        if self.retry and pc in self.opening:
            self.retry = False
            self.paused = lambda: None
            u.emu_stop()
        elif not resumed and self.events.get(pc):
            self.resume.add(site)
            self.paused = self.events[pc].popleft()
            u.emu_stop()
        elif pc in self.due:
            name, period = self.due[pc]
            gap = self.m.now - self.last[name]
            self.last[name] = self.m.now
            self.stats[name] += 1
            self.stats[name + "_max"] = max(gap, self.stats[name + "_max"])
            self.stats[name + "_late"] += int(gap > period)

    def sample(self):
        m = self.m
        m.sample_external()
        if m.autonomous and not m.peer and m.spi:
            m.flag(0x81040,128)
        if m.rx[1] or (m.domain and m.serial[1].ore):
            m.flag(0x81040, 512)
        if m.peer and (m.rx[0] or (m.domain and m.serial[0].ore)):
            m.flag(0x81030, 1 << 27)

    def pending(self):
        m = self.m
        s = m.cp[12, 0]
        if s & 7 != 1:
            return None
        if m.auto_native:
            w=m.c.words
            p=[w[0x81030//4]&w[0x81060//4],w[0x81040//4]&w[0x81070//4]]
            if not (p[0] or p[1]):return None
        else:
            p = [m.c.get(IO + 0x81030 + k) & m.c.get(IO + 0x81060 + k) for k in (0, 16)]
        for ch, bit in ((0, 1 << 28), (1, 1024)):
            if self.baud[ch] and not self.credit[ch]:
                p[ch] &= ~bit
        best = None
        for v, b, k in SOURCES:
            if v==27 and not m.autonomous:
                continue
            if not p[k // 16] & b or v in self.stack:
                continue
            ipc = (m.c.get(IO + 0x81090 + 16 * (v // 4)) >> (8 * (v % 4))) & 31
            if ipc >> 2 > ((s >> 10) & 63):
                best = max(best or (0, 0), (ipc, -v))
        if best:
            return best[0] >> 2, -best[1]

    def drain(self):
        m = self.m
        while (item := self.pending()) is not None:
            if self.remaining <= 0:
                self.stats["saturated"] += 1
                return
            self.remaining -= 1
            pri, v = item
            cp = m.cp
            u = m.u
            ctx = None if m.autonomous else u.context_save()
            saved = cp[12, 0], cp[13, 0], cp[14, 0]
            pc = u.reg_read(PC)
            self.trace.append((tuple(self.stack), v, pc))
            self.stack.append(v)
            self.stats["depth"] = max(self.stats["depth"], len(self.stack))
            self.stats["preempt"] += int(pc != BASE + IDLE)
            m.irqs[v] += 1
            cp[14, 0] = pc
            cp[13, 0] = (cp[13, 0] & ~0xFC00) | (pri << 10)
            cp[12, 0] |= 2
            m.active = True
            m.returned = False
            try:
                u.reg_write(PC, cp[15, 1] + 0x200 + 32 * v)
                m.execute(25000)
                if not m.returned:
                    raise RuntimeError(f"ISR {v} failed to return")
                if v == 0 and not m.autonomous:
                    self.work = True
            finally:
                if m.autonomous:
                    # The guest frame restored EPC and Status. Model only ERET.
                    if m.returned:
                        if cp[14,0]!=pc or cp[12,0]!=(saved[0]|2):
                            raise RuntimeError("bad native IRQ frame")
                        cp[12,0] &= ~2
                        u.reg_write(PC,cp[14,0])
                else:
                    u.context_restore(ctx)
                    cp[12, 0], cp[13, 0], cp[14, 0] = saved
                self.stack.pop()
                m.active = bool(self.stack)
                m.returned = False

    def execute(self, budget):
        m = self.m
        for _ in range(256):
            self.paused = False
            if m.auto_native and not self.profiling and not self.hooks:
                from auto_speed import execute
                execute(m,budget)
            else:
                m.u.emu_start(m.u.reg_read(PC), 0 if m.autonomous else BASE + IDLE, count=budget)
            if self.paused:
                fn = self.paused
                self.paused = False
                fn()
                self.sample()
                if m.cp[12, 0] & 2:
                    self.retry = True
                    for pc in self.opening:
                        self.hook(pc)
                self.drain()
                continue
            if not m.active and m.u.reg_read(PC) != BASE + IDLE:
                raise RuntimeError("foreground stalled")
            return
        raise RuntimeError("too many injections")

    def uart_quantum(self, remaining):
        # UART events retain the old 125 us observation grid. The timed
        # peripheral model owns its finer deadlines and stays in fixed mode.
        if not any(self.baud):
            return remaining
        m=self.m
        if (not self.event_uart or m.timing or m.domain or self.timeline
                or not m.peer or m.panel_bus or any(m.rx) or not m.autonomous):
            return min(remaining,4500)
        # A pending TX ISR can refill the UART on the next credit. Retain
        # the original service interval whenever its interrupt is enabled.
        if (m.c.get(IO+0x81060)&(1<<28) or m.c.get(IO+0x81070)&1024):
            return min(remaining,4500)
        # Keep the response window paced after the final RX octet.
        if m.now<self.serial_until:
            return min(remaining,4500)
        due=remaining
        for ch,q in enumerate(self.incoming):
            if q:
                rate=self.baud[ch]*4500
                slots=(360000000-self.rx_fraction[ch]+rate-1)//rate if rate else 1
                due=min(due,slots*4500)
        self.coalesced_uart+=max(0,(due-1)//4500)
        return due

    def step(self, delta):
        m = self.m
        start = self.clock
        if self.profiling:
            self.cost.clear()
        self.remaining = self.limit
        remaining = delta
        while remaining:
            quantum = self.uart_quantum(remaining)
            if m.domain is not None:
                due=(m.cp[11,0]-m.cp[9,0])&0xffffffff
                quantum=min(quantum,due or quantum)
            if quantum==remaining and self.spi_edge is not None:
                m.spi.append(self.spi_edge)
                self.spi_edge=None
            self.advance(quantum)
            remaining -= quantum
        if self.profiling:
            for source, count in self.cost.items():
                key = f"peak_{source}"
                self.stats[key] = max(self.stats[key], count)
            self.stats["max_instructions"] = max(
                self.stats["max_instructions"], self.clock - start
            )
            self.stats["over_budget"] += int(self.clock - start > 2 * delta)
        for name, period in self.due.values():
            if m.now - self.last[name] > period:
                self.stats[name + "_overdue"] += 1

    def advance(self, delta):
        m = self.m
        for ch, rate in enumerate(self.baud):
            if rate:
                self.credit[ch], self.fraction[ch] = divmod(
                    self.fraction[ch] + delta * rate, 360000000
                )
            if self.incoming[ch]:
                n, self.rx_fraction[ch] = divmod(
                    self.rx_fraction[ch] + delta * rate, 360000000
                )
                for _ in range(
                    min(n if rate else len(self.incoming[ch]), len(self.incoming[ch]))
                ):
                    b = self.incoming[ch].popleft()
                    if self.event_uart and rate:
                        self.serial_until=m.now+delta+36000
                    if m.timing:
                        m.timing.rx(ch, b)
                    else:
                        m.rx[ch].append(b)
        if m.timing:
            m.timing.advance(m.now + delta)
        self.sample()
        if m.autonomous:
            m.scan_advance(delta)
        m.now += delta
        prev = m.cp[9, 0]
        m.cp[9, 0] = (prev + delta) & 0xFFFFFFFF
        if 0 < ((m.cp[11, 0] - prev) & 0xFFFFFFFF) <= delta:
            m.flag(0x81030, 1)
        self.drain()
        if not m.autonomous and not m.wdt_period and m.now - self.last_work >= self.timeout and not self.watchdog:
            self.watchdog = True
            self.stats["watchdog"] += 1
            m.c.put(0x118, 0)
            m.c.put(0x108, m.c.get(0x108) | 32)
            m.c.put(0x104, 12)
        if m.autonomous and self.remaining and not self.stalled:
            # Resume at the saved PC. Yield when the guest returns to idle.
            pc = m.u.reg_read(PC)
            if pc != BASE + IDLE:
                raise RuntimeError("invalid idle return")
            self.running=False
            m.execute(25000)
            self.drain()
        elif self.work and self.remaining and not self.stalled:
            self.work = False
            m.u.reg_write(PC, BASE + 0x1124)
            m.execute(25000)
            self.last_work = m.now
            self.stats["work"] += 1
            self.drain()
        if m.panel_bus:
            m.panel_bus.service(self,delta)

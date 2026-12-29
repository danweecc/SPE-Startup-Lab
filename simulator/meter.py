"""External counter models. Time is CP0 Count units, frequency in kHz."""


def profile(buf, z):
    """Read the actual RD0 pattern and the instruction following the TMR4 read."""
    (gate,) = [k for k, v in z.items() if v.startswith("sw ") and "0x60d0(" in v]
    (read,) = [k for k, v in z.items() if v.startswith("lw ") and "0xc10(" in v]

    def imm(k):
        return int(z[k].split()[-1], 0)

    table = (imm(gate - 44) << 16) + imm(gate - 40) - 0x9D000000
    pattern = buf[table : table + imm(gate - 4) + 1]
    mult = 2 if z[read + 4].startswith("sll ") else 1
    if (
        pattern not in (bytes(8) + b"\1", bytes(16) + b"\1\1")
        or pattern.count(0) * mult != 16
    ):
        raise ValueError("Unknown RF gate pattern")
    return dict(
        gate=gate,
        read=read,
        table=table,
        low=pattern.count(0),
        high=pattern.count(1),
        mult=mult,
    )


def direct_count(khz, mult):
    return int(khz / mult + 0.5)


class Divider:
    def __init__(self):
        # Effective ratio for functional tests. Pin 7 on the drawing is /4.
        self.divide = 8
        self.phase = self.q = self.last = self.edges = self.pending = 0
        self.open_counts = 0
        self.windows = []
        self.reset = True
        self.chip = None

    def observe_ic1(self, enabled=True):
        """Optional passive shadow, kept out of stock CPU scheduling."""
        from ic1_model import EdgeCapture
        self.capture_time=0
        self.capture=EdgeCapture() if enabled else None
        return self.capture

    def step(self, r, khz):
        m = r.m
        if self.chip is not m:
            self.__init_for_chip(m)
        high = bool(m.lines.get(3, 0) & 1)
        # Within a CPU slice, place RD0 transitions at Compare. Carry the
        # remainder into the next period so small signed trims are visible.
        until = (m.cp[11, 0] - m.cp[9, 0]) & 0xFFFFFFFF
        domain=getattr(m,'domain',None)
        if domain:
            until=round(until*36e6/domain.count_hz) if domain.state=='running' else 0
        now = until if 0 < until <= r.delta else r.delta
        ticks = self.pending + now
        self.pending = r.delta - now
        m.ic1_after = False
        capture=getattr(self,"capture",None)
        if capture is not None and not (m.c.get(0x1F881030)&32):
            capture.clear_flag()
        start_phase=self.phase
        self.phase += khz * ticks
        n = int(self.phase // 36000)
        self.phase -= 36000 * n
        if high:
            if capture is not None and (self.q & (self.divide//2)):
                capture.edge(self.capture_time)
            if not self.reset:
                self.last = self.edges
                self.windows.append((r.time, self.open_counts / 36000, self.last))
                if len(self.windows) > 1024:
                    del self.windows[:512]
            self.open_counts = self.edges = self.q = 0
        else:
            self.open_counts += ticks
            d = self.divide
            pulses = (self.q + n + d // 2) // d - (self.q + d // 2) // d
            account=getattr(m,'irq_budget',None)
            if account is not None and m.c.get(0x1F881060)&32 and (m.c.get(0x1F802000)&0x8007)==0x8001:
                account.edges+=(self.q+n)//(d//2)-self.q//(d//2)
            if capture is not None and n:
                half=d//2
                transitions=(self.q+n)//half-self.q//half
                capture.batch(transitions,lambda j:self.capture_time+
                              round(((half-self.q%half+j*half)*36000-start_phase)/khz))
            self.q = (self.q + n) & 4095
            if pulses:
                if not getattr(m,'autonomous',False) or (m.c.get(0x1F802000)&0x8007)==0x8001:
                    m.ic1_after = pulses > 1
                    m.flag(0x81030, 32)
                if m.c.get(0x1F800C00) & 0x807A == 0x800A:
                    self.edges += pulses
                    addr = 0x1F800C10
                    m.c.put(addr, (m.c.get(addr) + pulses) & 0xFFFFFFFF)
        if capture is not None:
            self.capture_time+=ticks
        self.reset = high

    def __init_for_chip(self, m):
        self.chip = m
        self.reset = True
        self.pending = self.edges = self.q = self.open_counts = self.last = 0
        self.windows.clear()

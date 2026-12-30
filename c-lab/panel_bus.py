"""Replacement CPU1 PMP link. All layout, caching and transfers run in MIPS C."""

from pathlib import Path
import os
from t6963 import LCD, SAP1024B
from unicorn import UC_MEM_READ
from continuous import BASE, PC, IO

FONT = Path(__file__).resolve().parent.parent.joinpath("evidence", "spe-font.bin").read_bytes()
SIM = IO + 0x70000


class PanelBus:
    def __init__(self, m, osc=2457600):
        from build import image_file, ELFFile

        with image_file("1graphic" if getattr(m,"autonomous",False) else "1watch").open("rb") as f:
            self.text_address = (
                ELFFile(f)
                .get_section_by_name(".symtab")
                .get_symbol_by_name("display_bytes")[0]["st_value"]
                & 65535
            )
        self.m = m
        cls = SAP1024B if os.environ.get("SPE_LCD_MODULE") == "LT-24064A1-603" else LCD
        self.d = cls(osc=osc, memory=m.lcd)
        # WAITM=6 gives seven clocks, two more than stock.
        self.d.rd = 556
        self.d.wr = 584
        self.latched = 0
        self.address = 0
        self.mode = 0x2e3
        self.outputs = None
        self.refreshes = 0
        self.until = 0
        self.hold = False
        self.visits = 0
        self.peak = 0
        self.flips = 0
        self.visible_writes = 0
        self.dirty_cells = 0
        self.graph_bytes = 0
        self.font_bytes = 0
        self.observe = None
        self.overrun = 0
        self.next_ns = m.now * 1000 // 36
        self.servicing = False

    def service(self, dispatch, delta):
        # Separate idle opportunities. One C call attempts at most one
        # command/data byte. No geometry or transfer completion on host.
        m = self.m
        if getattr(m,"autonomous",False) or dispatch.stalled or dispatch.watchdog:
            return
        start = m.now * 1000 // 36
        end = start + delta * 1000 // 36
        self.next_ns = max(self.next_ns, start)
        while self.next_ns + 25000 <= end:
            flag = m.c.get(SIM + 252 * 4)
            if not flag or flag == 10:
                break
            self.d.now = max(self.d.now, self.next_ns)
            self.servicing = True
            before = dispatch.clock
            try:
                m.u.reg_write(PC, BASE + 0x1180)
                m.execute(25000)
            finally:
                self.servicing = False
            cost = dispatch.clock - before
            self.peak = max(self.peak, cost)
            self.visits += 1
            self.next_ns += max(25000, (cost * 1000 + 71) // 72)
            dispatch.drain()

    def access(self, a, op, value):
        m = self.m
        d = self.d
        if getattr(m,'register_timing',False):
            from mx_timing import cycles_ns
            if a == IO+0x7010 and op != UC_MEM_READ:
                self.mode = value & 0x7fff
            d.rd,d.wr = cycles_ns(self.mode,m.domain.pb_hz)
            d.now=max(d.now,int(m.now*1e9/m.domain.count_hz))
        elif getattr(m,"autonomous",False):
            d.now=max(d.now,m.now*1000//36)
        if a == IO + 0x7040:
            # PMADDR alone does not change U9. A bus cycle latches all 8 bits.
            self.outputs = self.address
            m.led = self.outputs & 248
            if self.outputs & 2:
                assert op == UC_MEM_READ
                self.refreshes += 1
                m.c.put(a, self.latched)
                self.latched = 0xff
                return
        if op == UC_MEM_READ:
            if a == IO + 0x7010:
                # Model an intervening SFR access at the PMP boundary.
                d.now += d.rd
                m.c.put(a, self.mode | (32768 if self.hold or d.now < self.until else 0))
            elif a == IO + 0x7040:
                m.c.put(a, self.latched)
                if self.address & 1:
                    self.latched = d.status()
                elif d.auto_read or d.read_latch is not None:
                    value = d.read_data()
                    if value is not None:
                        self.latched = value
                self.until = d.now
        elif a == IO + 0x7020:
            self.address = value & 255
            m.pm = self.address & 7
        elif a == IO + 0x7040:
            if (self.address & 7) not in (4, 5):
                raise AssertionError("invalid LCD address")
            if d.now < self.until:
                self.overrun += 1
            before = (d.display, d.reg[64] if d.display & 4 else d.reg[66])
            pointer = d.ptr
            prior = d.stores
            d.write(bool(self.address & 1), value & 255)
            if prior != d.stores:
                if pointer < 5120:
                    self.graph_bytes += 1
                elif pointer >= 7168:
                    self.font_bytes += 1
                else:
                    self.dirty_cells += 1
                if d.display & 4:
                    home = d.reg[64]
                    if home <= pointer < home + 320 or (
                        7168 <= pointer < 8192
                        and (128 + (pointer - 7168) // 8) in d.ram[home : home + 320]
                    ):
                        self.visible_writes += 1
                if d.display & 8 and d.reg[66] <= pointer < d.reg[66] + 2560:
                    self.visible_writes += 1
            if before != (d.display, d.reg[64] if d.display & 4 else d.reg[66]):
                self.flips += 1
            self.until = d.now
            m.writes = d.stores
            m.pointer = d.ptr
            if self.observe:
                self.observe(d)

    def bitmap(self):
        groups = self.d.raster(FONT)
        return b"".join(
            ((a << 18) | (b << 12) | (c << 6) | d).to_bytes(3, "big")
            for a, b, c, d in zip(groups[::4], groups[1::4], groups[2::4], groups[3::4])
        )

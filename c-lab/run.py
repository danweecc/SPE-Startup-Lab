"""Run our two C applications on virtual boards, with no SPE package."""

import sys
from collections import Counter, deque

from build import ROOT, build, readback

sys.path.insert(0, str(ROOT.parent / "simulator"))
from continuous import IO, Chip, PC
from unicorn import UC_MEM_READ
from mx_reset import ResetController, ResetRead
from expander import Bus
from flash import PAGE, PF, Pair
from guest import Demo, Guest
from lab import picture
from peripherals import Board
from scope import Capture

SIM = IO + 0x70000
STATES = [
    "BOOT",
    "WAIT_POWER",
    "SYNC",
    "IDLE",
    "GUARD",
    "FILTER",
    "ANTENNA",
    "INDUCTOR",
    "CAPACITOR",
    "SETTLE",
    "READY",
    "TX",
    "FAULT",
]
FIELDS = [
    "ms",
    "state",
    "fault",
    "good",
    "sent",
    "received",
    "permit",
    "band",
    "antenna",
    "l",
    "c",
    "model",
]
MODELS = {"small": 0, "2k": 1, "1k-taurus": 2}


def install(pair, images, cut=None):
    for i, (chip, image) in enumerate(zip(pair.chips, images, strict=True)):
        for off in range(0, len(image), PAGE):
            chip.erase(PF + off)
            if cut == (i, off):
                pair.verify(images)
                raise RuntimeError("No interruption detected")
            chip.write(PF + off, image[off : off + PAGE])
    pair.verify(images)
    return [bytes(c.pf[: len(b)]) for c, b in zip(pair.chips, images)]


class Core(Guest):
    def __init__(self, buf, side, model, *, strict=False, retained=None, wdt_reset=False, attach=None, domain=None):
        self.domain=domain
        self.register_timing = getattr(domain,'register_timing',False)
        self.adc_ticks = 512
        self.scan_index = 0
        self.defer_start=domain is not None
        if self.defer_start:
            from mx_io import Pins,SerialLine
            self.gpio=Pins()
            self.serial=[SerialLine(self,ch) for ch in range(2)]
            self.start_image_bytes=buf
        self.attach=attach
        self.wdt_reset = wdt_reset
        self.wdt_period = self.wdt_age = self.wdt_feeds = 0
        self.wdt_peak = 0
        self.halted = False
        self.pair_spi = None
        self.ack_frame = None
        self.first_panel_address = None
        self.panel_low_cycles = 0
        self.retained = retained
        from reset_pads import ResetPads
        self.reset_sfr = ResetController()
        self.pads = ResetPads()
        self.strict = strict
        self.adc_stalled = False
        self.private_writes = set()
        self.capture_queues=[deque(maxlen=4) for _ in range(5)]
        self.capture_reads=[0]*5
        self.panel_bus = None
        self.pots = [None, None]
        self.pot_bus = False
        self.pot_log = deque(maxlen=512)
        self.pot_pending = None
        self.timing = None
        self.recent = deque(maxlen=10)
        self.bus = [[], []]
        self.ee = bytearray([255]) * 262144
        self.eeops = Counter()
        self.changes = []
        self.ee_absent = False
        self.i2c = Bus()
        self.model = model
        self.spec = {"sha": None}
        self.clock_writes = []
        self.samples = 0
        self.autonomous = buf[0x1120:0x1124] == b"AUTO"
        if self.autonomous:
            from mx_eeprom import Storage
            self.storage=Storage()
        self.scan_ticks=0
        self.adc_due = None
        self.scan_log = Counter()
        self.watch_image = self.autonomous or buf[0x1120:0x1124] == b"WORK"
        super().__init__(buf, side, startup_budget=33000 if self.watch_image else 15000)
        if not self.defer_start:
            self.finish_start(buf,attach)

    def start_locked(self):
        if not self.defer_start or self.domain.state!='running': raise RuntimeError("Clock not ready")
        attach=self.attach
        self.start_image(33000)
        self.defer_start=False
        self.finish_start(self.start_image_bytes,attach)

    def finish_start(self,buf,attach):
        if attach is None:
            self.port.update({0: 0xC001, 5: 4096})
        self.sample_external()
        self.has_work = self.watch_image
        if self.has_work:
            from dispatch import Dispatch

            self.dispatch = Dispatch(self)
            self.dispatch.prologues(buf)
            self.execute = self.dispatch.execute
        if attach is None:
            self.adc[0] = self.adc[5] = 75

    def arm_watchdog(self, ms):
        self.wdt_period = ms * 36000
        self.wdt_age = 0
        self.c.put(IO,0x8000)

    def step(self, delta, *, wall=None):
        if self.wdt_period:
            # Independent wall clock, including a fully stopped CPU.
            self.wdt_age += delta if wall is None else wall
            self.wdt_peak=max(self.wdt_peak,self.wdt_age)
            if self.wdt_age >= self.wdt_period:
                self.dispatch.watchdog = True
                return
            if self.halted or not delta:
                return
        if self.has_work:
            if not self.reset_sfr.triggered:
                try:
                    return self.dispatch.step(delta)
                except ResetRead:
                    pass
            return
        super().step(delta)

    def execute(self, budget):
        if self.autonomous and not hasattr(self,"reset_entry"):
            if self.attach is not None:
                self.attach(self)
                self.attach=None
            self.u.mem_write(0,bytes([0xa5])*32768)
        if self.autonomous:
            self.c.put(IO+0xf600,1)
        if self.wdt_reset:
            self.c.put(IO+0xf600,16)
        if self.retained is not None:
            self.u.mem_write(0x80, self.retained)
            if not self.wdt_reset:
                self.c.put(IO+0xf600,64)
            self.retained=None
        if (self.watch_image or self.strict) and not hasattr(self, "reset_entry"):
            # Synthetic in-memory reset vector. No SPE boot ROM or loader.
            import struct
            from continuous import PC

            self.reset_entry = 0xBFC00000
            self.u.mem_map(0x1FC00000, 4096)
            self.u.mem_write(
                0x1FC00000, struct.pack("<4I", 0x3C1A9D00, 0x375A1000, 0x03400008, 0)
            )
            self.u.reg_write(PC, self.reset_entry)
            for port in range(7):
                self.c.put(IO + 0x86000 + 64 * port, 65535)
        return super().execute(budget)

    def scan_advance(self,delta):
        cfg=self.c.get(IO+0x9000)
        if self.adc_stalled or cfg&0x8004!=0x8004:
            return
        mode=self.c.get(IO+0x9010)
        css=self.c.get(IO+0x9050)
        timing=self.c.get(IO+0x9020)
        count=1+((mode>>2)&15)
        if mode&0x402!=0x402 or count>8 or css.bit_count()!=count or css&self.pads.b.digital:
            raise RuntimeError("invalid split ADC scan")
        if self.register_timing:
            from mx_timing import conversion_ticks
            self.adc_ticks = conversion_ticks(timing, self.domain.pb_div)
            period = self.adc_ticks
        else:
            period=count*2*((timing&255)+1)*(12+((timing>>8)&31))
        groups,self.scan_ticks=divmod(self.scan_ticks+delta,period)
        for _ in range(groups):
            base=0x90f0 if mode&128 else 0x9070
            channels = [ch for ch in range(16) if css>>ch&1]
            for _ in range(1 if self.register_timing else count):
                ch = channels[self.scan_index]
                self.c.put(IO+base+16*self.scan_index,self.adc[ch])
                self.scan_log[ch]+=1
                self.scan_index = (self.scan_index+1)%count
            if self.scan_index:
                continue
            mode^=128
            self.c.put(IO+0x9010,mode)
            if self.c.get(IO+0x81040)&2:
                self.scan_log["overrun"]+=1
            self.flag(0x81040,2)
            self.dispatch.drain()

    def tach_edge(self, i, ms):
        base = IO + 0x2000 + 512 * i
        ctrl = self.c.get(base)
        if not (ctrl & 0x8000 and self.c.get(IO + 0x800) & 0x8000):
            return
        q = self.capture_queues[i]
        if len(q) < 4:
            q.append(int(ms * 36000 / 256) & 65535)
        else:
            ctrl |= 16
        self.c.put(base, ctrl | 8)
        self.flag(0x81030, 1 << (5 + 4 * i))

    def io(self, u, op, a, size, value, data):
        k = a - IO
        if self.domain is not None:
            if op!=UC_MEM_READ:
                if 0xf000<=k<0xf010 and self.reset_sfr.unlock!=2:
                    raise RuntimeError("Locked oscillator write")
                self.gpio.write(k,value)
                if k in (0x6010,0x6210):
                    self.serial[(k>>9)&1].enabled=value
                if k in (0x6014,0x6214) and value&2:
                    self.serial[(k>>9)&1].ore=False
            elif 0x86000<=k<0x861c0 and k%64==16:
                bank=(k-0x86000)//64
                self.c.put(a,self.gpio.sample(bank,self.pins(bank),getattr(self,'panel_contacts',())))
                return
        if self.autonomous and 0x5200<=k<=0x5260:
            return self.storage.access(self,k,op==UC_MEM_READ,value)
        if self.autonomous and k==0x9008 and op!=UC_MEM_READ and value&2:
            ch=(self.c.get(IO+0x9040)>>16)&15
            cfg=self.c.get(IO+0x9000)
            if not cfg&0x8000 or self.pads.b.digital & (1<<ch) or self.adc_due:
                raise RuntimeError(f"invalid conversion AN{ch}")
            self.c.put(IO+0x9000,cfg&~1)
            if self.register_timing:
                from mx_timing import conversion_ticks
                self.adc_ticks = conversion_ticks(self.c.get(IO+0x9020), self.domain.pb_div)
            self.adc_due=(self.now+self.adc_ticks,ch,self.adc[ch])
            return
        if self.autonomous and k==0x9000 and op==UC_MEM_READ and self.adc_due:
            due,ch,result=self.adc_due
            if self.now>=due and not self.adc_stalled:
                self.adc_due=None
                self.scan_log[ch]+=1
                self.c.put(IO+0x9070,result)
                self.c.put(a,self.c.get(a)|1)
        if self.autonomous and 0x70000<=k<0x71000:
            raise RuntimeError(f"private I/O at {u.reg_read(PC):08x}")
        if k==0x7040 and not self.peer:
            address = self.c.get(IO+0x7020)&255
            if self.first_panel_address is None:
                self.first_panel_address = address
            self.panel_low_cycles += int(not (address&4))
        if self.pair_spi and 0x5a10<=k<=0x5a20 and self.pair_spi.io(self,k,op==UC_MEM_READ,value):
            return
        if self.ack_frame and k==0x5a10 and op==UC_MEM_READ and self.ack_frame.busy:
            self.c.put(a,0x808 | int(bool(self.spi)))
            return
        if self.autonomous and k==8 and op!=UC_MEM_READ and value&0x8000:
            # Software enable. The fuse-selected timeout is a lab assumption.
            self.arm_watchdog(32)
            return
        if k==8 and op!=UC_MEM_READ and self.wdt_period and value&1:
            self.wdt_age = 0
            self.wdt_feeds += 1
            return
        if k==0xf604 and op!=UC_MEM_READ:
            self.c.put(IO+0xf600,self.c.get(IO+0xf600) & ~value)
            return
        if k in (0xf230, 0xf610, 0xf614, 0xf618):
            self.reset_sfr.access(k, op == UC_MEM_READ, value)
            return
        if 0x86040 <= k < 0x86080 or 0x86140 <= k < 0x86180 or 0x9060 <= k < 0x9070:
            if op != UC_MEM_READ:
                self.pads.write(k, value, u.reg_read(PC) & 0x7ffff)
            elif k in (0x86040, 0x86140, 0x9060):
                self.c.put(a, {0x86040: self.pads.b.tris, 0x86140: self.pads.f.tris,
                               0x9060: self.pads.b.digital}[k])
                return
        if self.strict:
            if op == UC_MEM_READ and a - IO in (0x2010, 0x2210, 0x2410, 0x2610, 0x2810):
                i = (a - IO - 0x2010) // 512
                q = self.capture_queues[i]
                if q:
                    self.c.put(a, q.popleft())
                    self.capture_reads[i] += 1
                if not q:
                    self.c.put(a - 16, self.c.get(a - 16) & ~24)
                return
            if SIM <= a < SIM + 4096:
                slot = (a - SIM) // 4
                if op == UC_MEM_READ or slot not in (
                    39,
                    40,
                    153,
                    154,
                    960,
                    972,
                    976,
                    980,
                    984,
                    988,
                ):

                    kind = "read" if op == UC_MEM_READ else "write"
                    from strict_peer import location

                    pc = u.reg_read(PC)
                    raise RuntimeError(
                        f"strict CPU2 {kind} slot {slot} PC={pc:08x} {location(pc)}"
                    )
                self.private_writes.add(slot)
                return
            if (
                a - IO == 0x9008
                and op != UC_MEM_READ
                and self.adc_stalled
                and self.c.get(IO + 0x9040) >> 16 == 1
            ):
                self.c.put(IO + 0x9000, 0x8000)
                return
        if hasattr(self, "panel_contacts") and op == UC_MEM_READ and a == IO + 0x86050:
            columns = self.lines.get(3, 0xffff)
            rows = 31
            for col, row in self.panel_contacts:
                if not columns & (1024 << col):
                    rows &= ~(1 << row)
            self.port[1] = (self.port.get(1, 0) & ~0x7c00) | (rows << 10)
        if self.pot_bus and SIM + 448 <= a < SIM + 456:
            raise RuntimeError("CPU1 attempted direct count injection")
        if a - IO == 0x5820 and op != UC_MEM_READ and not self.peer:
            if self.pot_bus:
                if (
                    self.lines.get(6, 0) & 4096
                    or self.pot_pending is not None
                    or value >> 8 not in (17, 18)
                ):
                    raise RuntimeError("Unframed pot transfer")
                self.pot_pending = value
                return
            if value >> 12 == 1:
                for j in (0, 1):
                    if value & (256 << j):
                        self.pots[j] = value & 255
            return
        if self.pot_bus and op!=UC_MEM_READ and a-IO==0x861a8 and value&4096 and self.pot_pending is not None:
            word=self.pot_pending
            self.pots[(word>>8)-17]=word&255
            self.pot_log.append((self.now,word))
            self.pot_pending=None
        if self.panel_bus and a-IO in (0x7010,0x7020,0x7040):
            return self.panel_bus.access(a,op,value)
        if self.timing and self.timing.io(u, op, a, a - IO, value):
            return
        if getattr(self, "has_work", False) and a - IO in (
            0x6010,
            0x6210,
            0x6020,
            0x6220,
        ):
            ch = ((a - IO) >> 9) & 1
            d = self.dispatch
            if d.baud[ch]:
                if op == UC_MEM_READ and a & 255 == 16:
                    self.c.put(
                        a, int(bool(self.rx[ch])) | (512 if not d.credit[ch] else 0)
                        | (2 if self.domain and self.serial[ch].ore else 0)
                    )
                    return
                if op != UC_MEM_READ and a & 255 == 32:
                    if not d.credit[ch]:
                        raise RuntimeError("UART TX overrun")
                    d.credit[ch] -= 1
                    if d.event_uart:
                        d.serial_until=self.now+max(36000,(360000000+d.baud[ch]-1)//d.baud[ch])
        if a == SIM + 12:
            self.c.put(a, self.model)
        # The lab mailbox is plain RAM, not a PIC32 CLR/SET/INV register bank.
        if SIM <= a < SIM + 0x1000:
            return
        if a == IO + 0x5A20:
            if (op!=UC_MEM_READ and self.ack_frame and value>>26==58 and value&(1<<17)):
                self.ack_frame.start(self,value)
                return
            if op != UC_MEM_READ and getattr(self, "shift", None) is not None:
                self.shift.send(value)
                return
            return Board.io(self, u, op, a, size, value, data)
        return Chip.io(self, u, op, a, size, value, data)

    def screen(self):
        if not self.panel_bus:
            return super().screen()
        # Graphical pages can occupy the old character address. The
        # remote protocol continues to use CPU1's independent text buffer.
        data=self.u.mem_read(self.panel_bus.text_address,320)
        return ["".join(chr(x+32) if x<95 else "~" for x in data[i:i+40])
                for i in range(0,320,40)]

    def report(self):
        import struct

        values = struct.unpack("<12I", self.u.mem_read(0x100, 48))
        return dict(zip(FIELDS, values))

    @property
    def link_state(self):
        return (
            "fault"
            if self.report()["fault"]
            else "ready"
            if self.report()["good"] == 3
            else "checking"
        )

    @property
    def state(self):
        return STATES[self.c.get(0x104)]


class Bench(Demo):
    def __init__(self, model="small", pair=None):
        self.model = model
        self.flash = pair or Pair()
        images = install(self.flash, [readback(i) for i in (1, 2)])
        self.boards = [Core(b, i, MODELS[model]) for i, b in enumerate(images)]
        self.m, self.p = self.boards
        for slot in (60, 61, 77, 80, 81):
            for ant in (0, 1):
                k = 0x10400 + slot * 3 + 1024 * ant
                self.m.ee[k : k + 3] = bytes(
                    [slot + ant * 10, slot + 100 + ant * 10, 0]
                )
        self.power(True)
        self.freq(7140)
        self.ptt = 0
        self.link = True
        self.n = 0
        self.trace = deque(maxlen=100)
        self.scope = Capture()
        from types import SimpleNamespace

        self.board = SimpleNamespace(vout=0, amps=0, live=True)
        from connectors import Connectors

        self.io = Connectors(self)
        self.time = 0

    def note(self, text):
        print(text, flush=True)

    def send(self, data):
        self.m.rx[1].extend(data)

    def freq(self, khz):
        self.m.c.put(SIM + 4, khz)

    def power(self, good):
        self.p.c.put(SIM, int(good))

    def key(self, k):
        self.m.c.put(SIM + 8, k)

    def enable(self, on):
        self.m.c.put(SIM + 16, int(on))

    def setptt(self, on):
        self.ptt = int(on)
        self.p.port[5] = 0 if on else 4096

    def run(self, ms):
        for _ in range(ms):
            self.advance(18000, self.link)
            self.time += 0.5
            self.n += 1
            self.trace.append(
                (
                    self.n,
                    self.time,
                    self.m.c.get(0x110),
                    self.p.c.get(0x110),
                    0,
                    0,
                    0,
                    0,
                    1,
                    1,
                )
            )
            if self.scope:
                self.scope.sample(self)
            self.advance(18000, self.link)
            self.time += 0.5
            if self.scope:
                self.scope.sample(self)
        return self.m.state, self.p.state


def demo(model):
    b = Bench(model)

    def step(label, ms):
        states = b.run(ms)
        print(
            f"{b.time:5.0f} ms  {label:16} {states[0]:12} {states[1]:12} {b.m.i2c.decode()}"
        )

    step("startup", 80)
    b.enable(True)
    b.setptt(True)
    step("PTT", 10)
    b.freq(7160)
    step("7160 kHz", 55)
    b.freq(14200)
    step("14200 kHz", 70)
    b.setptt(False)
    b.key(4)
    step("ANT2", 60)
    b.key(0)
    b.link = False
    step("SPI cut", 3)
    b.scope.export(ROOT / "build" / f"{model}-trace.csv")
    (ROOT / "build" / f"{model}-fault.ppm").write_bytes(picture(b.m))
    return b


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=MODELS, default="small")
    parser.add_argument("--panel", action="store_true")
    parser.add_argument(
        "--serve", action="store_true", help="LAB bridge on 127.0.0.1:17332"
    )
    parser.add_argument(
        "--spi-loss",
        action="store_true",
        help="cut the simulated SPI link after boot in --serve mode",
    )
    opts = parser.parse_args()
    if opts.spi_loss and not opts.serve:
        parser.error("--spi-loss requires --serve")
    build()
    if opts.serve:
        from bridge import Bridge

        b = Bench(opts.model)
        b.run(80)
        if opts.spi_loss:
            b.link = False
        bridge = Bridge(17332)
        try:
            while True:
                bridge.poll(b)
                b.run(1)
        except KeyboardInterrupt:
            pass
        finally:
            bridge.close()
    elif opts.panel:
        from controls import launch

        launch(opts.model)
    else:
        demo(opts.model)

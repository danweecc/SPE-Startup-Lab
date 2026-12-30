"""Continuous offline CPU pair. Only the loopback LAB transport is exposed."""

import counter_fit
import argparse, math, os, sys, time
from pathlib import Path
from types import SimpleNamespace
from settings_lab import Pair, Server, serve, front_panel
from settings import SIM, build, create, defaults, transaction

from tune_tables import tables, read
from relay_bank import Contacts, Timing
from rf_path import Monitor, PowerTail
from plant import counts, gamma
from reference_tune import MatchedDetector, Network, PROFILES
from scalar_fit import probes
from fit_bench import calibrate
from flash import catalog

MODES = [
    "STARTING",
    "STANDBY",
    "OPERATE",
    "TX",
    "TUNING",
    "OFF",
    "FAULT",
    "HOLD",
    "MENU",
    "STANDBY_TX",
]
SPANS, GUARDS = tables()
CLOCK = {r["file"]: int(r["mult"]) for r in read("rf-clocks.csv")}
CLOCK["17_04_20_A.pk3"] = 1
IDENT = {
    r["build"]: int(r["identity"])
    for r in read("admission-37.csv")
    if int(r["default"])
}


def new_workspace(path, i, emergency=False):
    if not 0 <= i < len(catalog()):
        raise ValueError("invalid profile")
    image = bytearray(defaults(i))
    image[179 if catalog()[i]["name"].endswith("pk1") else 156] = IDENT[
        catalog()[i]["name"]
    ]
    create(path, i, bytes(image))
    if emergency:
        from page_bus import limit_journal

        limit_journal(path)


class Unified(Pair):
    def recover_pages(self, path, snapshot):
        from page_bus import boot

        return boot(path, snapshot, stimulus=getattr(self, "recovery_input", None))

    def __init__(self, path, write=False, *, strict=False, timed_relays=False, software_reset=False, watchdog_ms=0, framed_spi=False):
        if framed_spi and not strict:
            raise ValueError("Framed SPI requires strict pair")
        from pair_spi import PairSPI
        self.wire = PairSPI() if framed_spi else None
        if watchdog_ms and (not strict or timed_relays or watchdog_ms not in (16,32,64,128)):
            raise ValueError("Use a strict untimed pair and 16/32/64/128 ms")
        self.recovery_failed = False
        self.watchdog_ms = watchdog_ms
        if software_reset and (not strict or timed_relays):
            raise ValueError("Software reset requires the strict, untimed pair")
        self.software_reset = software_reset
        self.reset_events = []
        self.ack_stuck = False
        if timed_relays and not strict:
            raise ValueError("Timed relay experiment requires strict mode")
        self.timed_relays = timed_relays
        self.strict = strict
        self.enabled = False
        self.load = complex(82.81448, 27.41153)
        self.counter = 0
        self.network = Network()
        self.carrier = True
        self.lines = {2: False, 3: False}
        self.mult = 1
        super().__init__(None, path)
        self.write = write
        self.activate()

    def get(self, k):
        return self.m.c.get(SIM + 4 * k)

    def put(self, k, v):
        self.m.c.put(SIM + 4 * k, int(v))

    def activate(self):
        self.pulse_source = None
        self.clock = None
        if getattr(self,"features",0)&1:
            self.attach_panel()
        self.mult = CLOCK.get(catalog()[self.snapshot[0]]["name"], 2)
        if self.strict:
            from meter import Divider
            self.divider = Divider()
            self.delta = 18000
        self.suppression = None
        if not hasattr(self, "reset_reason"):
            self.reset_reason = "power-on"
        self.quiet_switch = False
        self.silent_ticks = 0
        self.forced = 0
        self.auto_pins = 0
        self.capture_mask = 15 if self.strict else 0
        self.board_active = False
        self.pa = None
        self.thermal = None
        self.transfer = None
        self.contacts = Contacts(Timing(5, 3, 1))
        self.rf_tail = PowerTail(1.5)
        self.rf_monitor = Monitor(0.1)
        self.bank_word = None
        self.filters = SimpleNamespace(coil=0)
        self.det = None
        self.put(57, self.write)
        self.wdt_trips = [0,0]
        if self.watchdog_ms:
            for chip in (self.m,self.p):
                chip.arm_watchdog(self.watchdog_ms)
        self.put(947, self.software_reset)
        self.put(106, self.carrier)
        self.put(63, 1)
        self.put(131, int.from_bytes(os.urandom(4), "little") or 1)
        self.put(132, self.snapshot[1])
        self.put(133, getattr(self, "features", 0))
        import preferences

        self.prefs = preferences.read(self.path, self.snapshot[0])
        self.apply_preferences()
        self.draft = None
        self.loop_radio = False
        self.radio_fault = "normal"
        self.radio_cursor = [0, 0]
        self.radio_power = [75, 75]
        self.io.set = lambda tag, value: self.lines.update({tag: value})
        self.enabled = True
        from page_bus import Bus

        self.saving = None
        self.keyed_save = False
        if not self.strict:
            self.p.c.put(SIM + 4 * 148, 1)
        self.pages = Bus(self.path, *self.snapshot[:2])
        self.pages.attach(self.m)
        self.advance(10)

    def queue_wake(self, cancel=False):
        if not (self.strict and self.board_active and self.pa and self.pa.supervised
                and self.mode == "OFF"):
            raise ValueError("Requires strict supervised OFF")
        self.put(940, 2 if cancel else 1)

    def standby_restart(self):
        """Compatibility call. Firmware still decides when the pair can reset."""
        self._restart_guard()
        old = self.m
        self.queue_wake()
        for _ in range(160):
            self.step()
            if self.m is not old and (not self.software_reset or self.get(943)):
                return
        self.put(940, 2)
        raise ValueError("Wait for cooperative shutdown")

    def _restart_guard(self):
        """Explicit paired wake for the strict supervised test fixture only."""
        if not (self.strict and self.board_active and self.pa and self.pa.supervised
                and self.mode == "OFF"):
            raise ValueError("Requires supervised OFF")
        b = self.board_status()
        if (not self.p.port[5] & 4096 or not self.p.port[3] & 0x4000
                or self.forced or self.auto_pins or any(self.m.adc[2:5])
                or (self.pa.bridge and any(self.m.adc[:2]))
                or self.get(137) == 1 or self.get(936) or self.transfer is not None
                or self.pages.pending or self.pages.request or not self.get(943)
                or self.saving is not None or self.get(960) or self.get(992)
                or self.get(1000) or self.get(1004) or not self.get(1008)
                or b["mask"] != 3 or b["cause"] != "none" or b["alarm"]
                or not 0 < b["an0"] < 225 or b["tach"] != 15):
            raise ValueError("Await idle inputs, storage, discharge and both inhibits")

    def _commit_wake(self):
        try:
            self._restart_guard()
        except ValueError:
            self.put(940,2)
            self.notice = "Restart withheld by board inputs"
            return
        b = self.board_status()
        prior = (self.get(131), self.p.session)
        pa = self.pa
        self.reset("warm")
        self.pa = pa
        self.peer_board(temperature=b["an0"], module=b["an8"], tach=b["tach"])
        # Require a new inhibited response from the replacement pair.
        for _ in range(160):
            self.step()
            if self.mode == "FAULT" or self.get(960) or self.get(992):
                break
            if (self.mode in ("HOLD", "STANDBY") and self.get(38) == 1 and self.get(1008)
                    and self.get(943) and self.get(942) == self.p.session
                    and self.get(131) != prior[0] and self.p.session != prior[1] and
                    self.board_status()["mask"] == 3 and not self.get(1000)):
                return
        self.recovery_failed = True
        self.put(110, 6)
        raise RuntimeError("Paired startup unconfirmed")

    def reset(self, reason=None):
        if reason is None:
            reason = (
                "watchdog"
                if self.m.dispatch.watchdog or self.p.dispatch.watchdog
                else "manual"
            )
        if reason not in ("brownout", "watchdog", "manual", "power-on", "warm"):
            raise ValueError(reason)
        held = reason in ("watchdog", "brownout") and not (self.p.port[5] & 4096)
        # Preserve external inhibit inputs during a pending recovery.
        rf = self.m.adc[2]
        pins = self.forced | self.auto_pins

        def recovery_input(m, bus, tick):
            m.adc[2] = rf
            m.c.put(SIM + 37 * 4, int(held))
            m.port[0] &= ~(pins << 14)

        self.recovery_input = recovery_input
        self.reset_reason = reason
        self.recovery_failed = False
        self.enabled = False
        self.counter = 0
        self.carrier = True
        self.notice = ""
        try:
            super().reload()
        except (RuntimeError, ValueError):
            # Freeze the previous pair. Only a fresh recovery may resume it.
            self.recovery_failed = True
            self.put(110, 6)
            self.put(149, 16)
            self.put(137, 7)
            self.m.c.put(0x118, 0)
            raise
        finally:
            self.recovery_input = None
        self.recovery_failed = False
        if held:
            self.p.port[5] &= ~4096
            self.m.c.put(0x108, self.m.c.get(0x108) | 32)
            self.m.c.put(0x104, 12)
        self.activate()

    def reload(self):
        if not self.enabled:
            return super().reload()
        self.snapshot = transaction(self.path)
        self.m.ee[:] = self.snapshot[2]
        self.m.changes.clear()
        self.put(117, 1)
        self.advance(35)
        self.fields = front_panel.fields(self.snapshot)
        self.issues = [v for bit, v in front_panel.ISSUES.items() if self.get(56) & bit]
        self.serial = bool(self.get(38))

    def advance(self, ms):
        for _ in range(int(ms * 2)):
            self.step()

    @property
    def mode(self):
        return MODES[self.get(110)]

    def idle(self):
        return self.mode in ("HOLD", "STANDBY", "MENU") and not (
            self.get(37) or self.m.adc[2] or self.get(42) or self.get(109)
        )

    def board_status(self):
        from lab import IO

        if not self.board_active:
            return None
        return dict(
            an0=self.p.adc[0],
            an8=self.p.adc[8],
            tach=self.capture_mask,
            alarm=bool(self.p.port[0] & 0x4000),
            period=self.p.c.get(IO + 0xA20),
            oc1=self.p.c.get(IO + 0x3020),
            oc2=self.p.c.get(IO + 0x3220),
            mask=(self.p.lines.get(1, 0) >> 14) & 3,
            owner=self.get(37),
            cause=(
                "none",
                "tach loss",
                "thermal",
                "module",
                "supply alarm",
                "rail",
                "link",
                "other",
            )[(self.get(32) >> 1) & 7],
        )

    def peer_board(self, *, temperature=75, module=75, tach=15, supply_alarm=False):
        """Opt-in isolated CPU2 ADC, capture flags and two active-low PTTs."""
        if not self.pa or not self.pa.supervised:
            raise ValueError("Requires supervised virtual PA")
        if any(
            type(n) != int or not 0 <= n <= 1023 for n in (temperature, module)
        ) or tach not in range(16):
            raise ValueError("Expected 10-bit ADC samples and a four-bit tach mask")
        p = self.p
        if not self.board_active:
            if self.mode not in ("STANDBY", "HOLD") or not p.port[5] & 4096:
                raise ValueError("Enable board in idle standby")
            self.dual_ptt(0, 1, 2)
            self.board_active=True
            if not self.strict:
                p.c.put(SIM + 1014 * 4, 0x50425244)
        p.adc[0], p.adc[8] = temperature, module
        p.port[0] = (p.port[0] & ~0x4000) | (0x4000 if supply_alarm else 0)
        self.capture_mask = tach

    def dual_ptt(self, mask, antenna1, antenna2):
        """Select two virtual SO2R routes and independent PTT levels for CPU2."""
        if mask not in range(4) or any(a not in range(7) for a in (antenna1, antenna2)):
            raise ValueError("PTT mask 0..3 and two antenna ports 0..6 required")
        if self.strict:
            self.put(1015, (self.get(1015) & ~255) | antenna1 | (antenna2 << 4))
        else:
            self.p.c.put(SIM + 1013 * 4, 4 | mask | antenna1 << 4 | antenna2 << 8)
        self.p.port[3] = (self.p.port.get(3, 0) & ~0x4000) | (0 if mask & 2 else 0x4000)
        if self.strict or self.board_active:
            # The RF plant consumes aggregate keying. The guest reads the
            # two pin levels independently through the virtual PORT registers.
            self.p.overrides[5] = (4096, 0 if mask & 1 else 4096)
        # Legacy plant still senses aggregate keying.
        self.p.port[5] = (self.p.port[5] & ~4096) | (0 if mask else 4096)

    def panel_press(self, key):
        if not self.strict:
            self.put(111, key)
            self.advance(2)
            return
        matrix = ((1,2,3,4,0), (5,6,7,8,9), (10,0,11,12,13), (14,15,16,0,17))
        if key not in range(1,18):
            raise ValueError("Unknown panel key")
        self.m.panel_contacts = [(j,row.index(key)) for j,row in enumerate(matrix) if key in row]
        try:
            self.advance(14)
        finally:
            self.m.panel_contacts = ()
        self.advance(14)

    def frequency(self, khz):
        if type(khz) != int or not 0 <= khz <= 60000:
            raise ValueError("invalid counter kHz")
        self.counter = khz
        if self.strict:
            return
        self.put(113, 0)
        if not khz:
            self.put(102, 0)
            self.put(1, 0)

    def apply_pins(self, auto=None):
        if auto is not None:
            self.auto_pins = auto
        self.m.port[0] = (self.m.port[0] & ~0xC000) | (
            (~(self.auto_pins | self.forced) & 3) << 14
        )

        self.m.sample_external()

    def protection_history(self):
        """Read CPU1's bounded volatile log, independent of virtual EEPROM."""
        import struct

        if not self.m.has_work:
            return dict(count=0, interrupts=[0, 0], events=[])
        data = self.m.u.mem_read(0x130, 16 + 16 * 44)
        count, drive, swr, lost = struct.unpack_from("<4I", data)
        events = []
        for n in range(max(0, count - 16), count):
            seq, source, tick, end, khz, watts, f, b, temp, mode, irq = (
                struct.unpack_from("<11I", data, 16 + 44 * (n % 16))
            )
            if seq != n + 1:
                continue
            events.append(
                dict(
                    seq=seq,
                    source="Drive" if source == 1 else "SWR",
                    ms=tick / 2,
                    duration=((end - tick) & 0xFFFFFFFF) / 2 if end else None,
                    khz=khz,
                    drive_w=watts,
                    forward_w=round(f * f / 512, 2),
                    swr=round((f + b) / (f - b), 2) if f > b else None,
                    temp_c=round(temp / 3, 1),
                    mode=MODES[mode],
                    irq=bool(irq&1),
                    severity=("persistent" if irq&2 else "transient" if irq&8 else "pending") if source==1 else None,
                    repeated=bool(irq&4),
                )
            )
        return dict(count=count, interrupts=[drive, swr], lost=lost, events=events)

    def inspect_tick(self):
        from state_backup import address, decode
        from settings import summary

        page = self.get(156)
        i, n, data, _ = self.snapshot
        index = self.get(159)
        if getattr(self, "view_key", None) == (page, index, n):
            return
        self.view_key = (page, index, n)
        two = catalog()[i]["name"].endswith("pk1")
        bands = 10 if i == 24 else 11 if two or (i == 25 and page == 3) else 12
        side, row = divmod(index % (2 * bands), bands)
        values = [side + 1, row, 0, 0, 0, 0, 0, int(not two)]
        if page == 1:
            assignments = summary(*self.snapshot)["assignments"]
            a = assignments[index % len(assignments)]
            values[2:5] = ([x["port"] for x in a["slots"]] + [255])[:3]
            values[5] = a["selected"]
        elif page == 2:
            # Interleave scopes and antennas so adjacent keys compare one frequency.
            scope = index % 2
            ant = 1 + (index // 2) % 6
            lo, hi, _, _, slot = SPANS[i][index // 12 % len(SPANS[i])]
            a = address(scope, ant, slot)
            try:
                record = decode(data[a : a + 3])
            except ValueError:
                record = None
            values = [scope + 1, ant, lo, hi, *(record or [255, 0, 0]), int(not two)]
        elif page == 3:
            for power in range(3):
                raw = data[0x8200 + (33 if two else 36) * side + row * 3 + power]
                values[2 + power] = self.prefs["levels"].get(
                    str(36 * side + row * 3 + power),
                    raw
                    if i != 24 and raw <= (50 if i == 9 else 100)
                    else (1 if i == 9 else 20) * (power + 1),
                )
        for j, x in enumerate(values):
            self.put(160 + j, x)

    def radio_tick(self):
        import exciter

        exciter.tick(self)

    def enable_transfer(self, timing=Timing(5, 3, 1)):
        if self.transfer is not None or self.mode != "STANDBY" or not (
            self.pa and self.pa.supervised and self.pa.bridge and self.p.port[5] & 4096
        ):
            raise ValueError("Transfer fixture requires idle supervised standby")
        self.transfer = Contacts(timing)
        self.put(936, 1)

    def plant_tick(self):
        if self.transfer is not None:
            x = self.transfer
            x.advance(self.time)
            cmd = self.get(937)
            for i, line in enumerate(("K_OUT", "KIN")):
                x.set(self.time, line, (cmd >> i) & 1)
            actual = int(x.k_out) | (int(x.actual.get("KIN", False)) << 1)
            self.put(938, actual | (4 if x.pending or actual != cmd else 0))
        if self.strict:
            self.divider.step(self,self.counter)
        elif self.counter and self.time % (8 // self.mult) == 0:
            edges = self.counter // self.mult
            if self.clock:
                edges = self.clock.edges(
                    self.counter,
                    self.mult,
                    self.m.adc[5] / 3,
                    not self.p.port[5] & 4096,
                )
            self.put(112, edges)
            self.put(113, self.mult)
        self.put(106, self.carrier)
        self.contacts.update(self.time, self.m.i2c, self.filters)
        # The smaller-board fixture uses expander 0x21 bits 10..15.
        bank = self.m.i2c.word(33) >> 10
        if bank != self.bank_word:
            for bit in range(6):
                self.contacts.set(self.time, "BANK" + str(bit), bank >> bit & 1)
            self.bank_word = bank
        dirty = bool(self.contacts.pending) or any(
            self.contacts.actual.get(k, False) != v
            for k, v in self.contacts.command.items()
        )
        self.put(96, dirty)
        source = self.suppression
        import exciter

        keyed = not self.p.port[5] & 4096
        if source:
            if not self.pa or not self.pa.bridge or self.quiet_switch:
                raise ValueError(
                    "guard requires the PA bridge and a single switching policy"
                )
            self.pa.drive = source.step(self.get(130), keyed)
        self.source_drive = exciter.drive(self) if self.pa else 0
        self.put(122, round(self.source_drive))
        # Independent synthetic input pickoff using RadioALC's voltage scale.
        self.put(
            151,
            round(1023 * (self.source_drive / 242) ** 0.5) if keyed and self.pa else 0,
        )
        armed = int(bool(self.pa and getattr(self.pa, "supervised", False)))
        if armed or self.get(968):
            self.put(968, armed)
            if not self.strict:
                self.p.c.put(SIM + 968 * 4, armed)
        if self.pa:
            self.pa.tick(self)
            if self.prefs["alc"]:
                self.put(151, self.pa.output["an4"])
            self.put(157, int(self.pa.output["bias"]))
            self.put(158, round(self.pa.output["reduction"] * 10))
        else:
            self.put(157, 0)
            self.put(158, 0)
        if self.pa or self.rf_tail.watts or self.rf_monitor.moving or dirty:
            power = (
                self.pa.output["watts"] + self.pa.output["through_w"] if self.pa else 0
            )
            residual = self.rf_tail.step(power)
            if residual < 1e-6:
                self.rf_tail.watts = 0.0
            if self.timed_relays and not power and residual > self.rf_monitor.threshold:
                # Sample the same decaying envelope via the virtual forward detector.
                self.m.adc[2] = max(self.m.adc[2], min(1023, round(math.sqrt(512 * residual))))
            if not power and residual > self.rf_monitor.threshold:
                self.put(96, int(dirty) | 2)
            drive = (
                self.pa.drive
                if (self.quiet_switch or source or armed) and self.pa and keyed
                else 0
            )
            self.rf_monitor.sample(
                self.time, self.contacts, lambda k: max(residual, drive)
            )
            if drive > 0 and dirty and self.quiet_switch:
                self.silent_ticks = 0
                self.put(128, 2)
                return
        if source:
            silent = (
                not self.pa.drive
                and not self.m.adc[2]
                and self.rf_tail.watts <= self.rf_monitor.threshold
            )
            self.put(
                129, 1 | (int(source.ack) << 1) | (int(silent) << 2) | (int(keyed) << 3)
            )
        elif self.get(129):
            self.put(129, 0)
        quiet = (
            self.quiet_switch
            and self.pa
            and self.pa.bridge
            and self.mode == "HOLD"
            and self.get(37)
            and not self.p.port[5] & 4096
            and self.pa.drive == 0
            and not self.pa.output["watts"]
            and not self.m.adc[2]
            and self.rf_tail.watts <= self.rf_monitor.threshold
            and not self.get(115)
            and not self.m.dispatch.watchdog
            and not self.p.dispatch.watchdog
        )
        self.silent_ticks = self.silent_ticks + 1 if quiet else 0
        self.put(128, self.silent_ticks >= 10)
        pulse_w = None
        if self.pulse_source is not None:
            pulse_w = self.pulse_source.step(self, dirty)
            if not 0 <= pulse_w <= 6553:
                raise ValueError("Invalid virtual probe level")
            self.put(1016, 65536 | round(pulse_w * 10))
            if pulse_w and not self.get(109):
                # After cancellation, hold normal routing until the probe decays.
                self.put(96, self.get(96) | 2)
        elif self.get(1016):
            self.put(1016, 0)
        if not self.get(109):
            if self.det is not None:
                self.m.adc[:2] = [0, 0]
                if self.notice == "Searching":
                    self.notice = "Search stopped"
            self.det = None
            return
        f = self.get(65)
        if self.det is None:
            self.notice = "Searching"
            self.det = MatchedDetector(701, *PROFILES["nominal"])
            x, y = calibrate(f, 701, 0.03, "nominal", *probes(f)[:2], self.network)
            self.put(88, x)
            self.put(89, y)
        i, j, h = self.contacts.network
        seen = self.network(f, self.load, i, j if h is not None else 0, h or 0)
        watts = (10 if pulse_w is None else pulse_w) if self.carrier else 0
        self.m.adc[:2] = self.det.sample(watts, gamma(seen), 0.5)
        fw, rv = counts(self.load, watts)
        self.put(104, fw)
        self.put(105, round(rv / 1.11))

    def stage_local(self, img, label, manual=False):
        from state_backup import masks, routes

        i, n, old = self.snapshot[:3]
        self.m.ee[:] = old
        self.m.changes.clear()
        if not self.write or self.get(137) or transaction(self.path)[:3] != (i, n, old):
            raise ValueError("stale or busy workspace")
        if img == old:
            self.notice = label
            if label == "SAVED":
                self.put(59, 1)
            return
        fields = list(masks(i))
        fields.extend(
            (a + j, 255)
            for a in routes(sorted({s[4] for s in SPANS[i]}))
            for j in range(3)
        )
        delta = bytearray(old)
        raw = bytearray()
        first = len(fields)
        end = 0
        for j, (a, mask) in enumerate(fields):
            raw.append(img[a] & mask)
            if old[a] != img[a]:
                delta[a] = (old[a] & ~mask) | raw[-1]
                first = min(first, j)
                end = j + 1
        if delta != img:
            raise ValueError("change outside CPU1 configuration and ATU masks")
        self.m.u.mem_write(0x4400 + first, bytes(raw[first:end]))
        self.keyed_save = manual and not (self.p.port[5] & 4096) and i != 24
        self.saving = label
        self.notice = "Saving"
        self.put(146, end)
        self.put(147, 2 if self.keyed_save else 1)
        self.put(145, first + 1)
        self.put(137, 1)

    def persist(self, target):
        if (
            not self.idle()
            or not self.p.port[5] & 4096
            or self.m.changes
            or bytes(self.m.ee) != self.snapshot[2]
        ):
            raise ValueError("idle standby required")
        self.stage_local(target, "Verified")
        for _ in range(20000):
            if not self.get(137):
                break
            if self.get(137) == 7:
                raise RuntimeError("EEPROM failure")
            self.step()
        if self.pages.internal:
            from page_bus import RESERVE

            expected = bytearray(target)
            expected[RESERVE] = self.snapshot[2][RESERVE]
            target = bytes(expected)
        if self.get(137) or self.snapshot[2] != target:
            raise ValueError("save interrupted")
        self.advance(35)

    def commit_match(self, manual):
        i, n, old = self.snapshot[:3]
        a = self.get(100)
        slot = self.get(101)
        bank, ant = self.get(92), self.get(93)
        addr = (
            65536
            + bank * 32768
            + (
                ant * 1024 + slot * 3
                if slot < 256
                else 8192 + ant * 2048 + 3 * (slot - 256)
            )
        )
        img = bytes(self.m.ee)
        l, c, h = img[a : a + 3]
        if not (
            self.write
            and not self.m.report()["fault"]
            and 1 <= ant <= 6
            and bank <= 1
            and a == addr
            and any(s == slot for *_, s in SPANS[i])
            and l <= 127
            and not h & 188
            and self.contacts.network == (l, c + 256 * (h & 3), h >> 6)
            and old[:a] == img[:a]
            and old[a + 3 :] == img[a + 3 :]
        ):
            raise RuntimeError("invalid virtual ATU commit")
        try:
            self.stage_local(
                img, "Manual match saved" if manual else "ATU saved", manual
            )
        except ValueError:
            self.m.ee[:] = old
            self.m.changes.clear()
            self.notice = "Workspace changed. Restart before saving."
            self.write = False
            self.put(57, 0)
            return

    def step(self):
        if getattr(self, "recovery_failed", False):
            return
        if not self.enabled:
            return super().step()
        if self.get(120):
            self.frequency(self.get(120))
            self.put(120, 0)
        self.put(132, self.snapshot[1])
        if self.draft and (
            not self.get(156)
            or self.get(156) != self.draft["page"]
            or self.get(159) != self.draft["index"]
        ):
            import lcd_edit

            lcd_edit.close(self)
        if self.get(156) and not self.draft:
            self.inspect_tick()
        if self.loop_radio:
            self.radio_tick()
        if getattr(self, "capture_mask", 0) and self.time % 10 == 0:
            for i in range(4):
                if self.capture_mask & (1 << i):
                    if self.strict:
                        self.p.tach_edge(i,self.time)
                    else:
                        self.p.flag(0x81030,1<<(5+4*i))
        self.plant_tick()
        if self.strict:
            self.p.adc_stalled=bool(self.pa and self.pa.freeze_samples)
        if self.get(137) == 1:
            if not self.pages.persisted:
                self.pages.revision = self.snapshot[1]
            self.pages.tick()
        if self.p.port[5] & 4096:
            self.keyed_save = False
        self.put(
            138,
            not self.write
            or (not self.p.port[5] & 4096 and not self.keyed_save)
            or bool(self.forced),
        )
        if self.software_reset and not self.wire:
            if self.p.ack_frame is None:
                from mx_reset import FinalFrame
                self.p.ack_frame=FinalFrame()
            self.p.ack_frame.advance(18000, self.ack_stuck)
        super().step()
        if self.get(137) in (2, 3):
            self.finish_transfer()
        if self.watchdog_ms:
            for cpu,chip in enumerate((self.m,self.p),1):
                if chip.dispatch.watchdog:
                    self.watchdog_restart(cpu)
        elif self.m.dispatch.watchdog or self.p.dispatch.watchdog:
            self.put(110, 6)
            self.m.c.put(0x108, self.m.c.get(0x108) | 32)
            self.m.c.put(0x104, 12)
        if self.get(114):
            manual = self.get(114) == 2
            self.put(114, 0)
            self.commit_match(manual)
        if self.software_reset and (self.m.reset_sfr.triggered or self.p.reset_sfr.triggered):
            # Model only the SFR side effect on the requesting core. No
            # coordination, simulated power cycle or forced reset of its peer.
            from single_reset import restart
            for cpu, core in enumerate((self.m,self.p),1):
                if core.reset_sfr.triggered:
                    self.reset_events.append((self.time,cpu,tuple(core.reset_sfr.events)))
                    restart(self,cpu)
                    if cpu==1:
                        self.put(947,1)
                        self.reset_reason="software"
        elif (not self.software_reset and self.strict and self.get(941)==4 and self.get(944) and self.get(945)
                and self.mode=="OFF" and not self.get(940)):
            self._commit_wake()

    def watchdog_restart(self,cpu):
        from single_reset import restart
        self.wdt_trips[cpu-1] += 1
        self.reset_events.append((self.time,cpu,("WDTO",)))
        # The guest keeps its own watchdog history. Stop only when the
        # virtual storage fixture cannot perform this reset.
        try:
            restart(self,cpu,interrupt=True,watchdog=True)
        except ValueError as exc:
            self.recovery_failed=True
            self.notice=str(exc)
            self.put(110,6)
            return
        if cpu==1:
            self.put(947,self.software_reset)
        self.reset_reason="watchdog"
        locked=(self.m if cpu==1 else self.p).report()["fault"]&256
        self.notice=(f"CPU{cpu} repeated watchdog lockout" if locked else
                     f"CPU{cpu} watchdog reset. Inspect before manual reset.")

    def finish_transfer(self):
        # CPU1 has already masked, written and read back the I2C changes.
        # Persist only the complete transaction, never individual bus writes.
        ok = self.get(137) == 2
        self.snapshot = self.pages.publish(self.m.ee)
        n = self.snapshot[1]
        self.fields = front_panel.fields(self.snapshot)
        self.m.changes.clear()
        self.put(132, n)
        if self.saving:
            self.notice = self.saving if ok else "Save aborted"
            if self.saving == "SAVED":
                self.put(59, 1 if ok else 2)
        if self.saving not in ("ATU saved", "Manual match saved") or not ok:
            self.put(117, 1)
        self.saving = None
        self.keyed_save = False
        self.put(137, 4 if ok else 5)

    def info(self):
        preview = self.get(1022)
        if self.mode not in ("STANDBY", "OPERATE") or self.get(109) or self.get(116):
            preview = 0
        return dict(
            mode=self.mode,
            cpu2_board=self.board_status(),
            pc_level=self.get(154),
            pc_status=[self.p.c.get(SIM + 4 * (153 + j)) for j in range(2)],
            radio_power=self.radio_power if self.loop_radio else None,
            editing=bool(self.get(169)),
            explorer=self.get(156),
            selftest=self.get(149),
            saving=self.saving,
            watchdog=[self.m.dispatch.watchdog, self.p.dispatch.watchdog],
            watchdog_trips=self.wdt_trips.copy(),
            mute_phase=self.get(130),
            reset_reason=self.reset_reason,
            boot_pair=[self.get(131), self.get(942)],
            paired=bool(self.get(943)),
            power_phase=("RUN", "DRAIN", "PARKED", "PREPARE", "COMMIT")[self.get(941)],
            wake_pending=bool(self.get(945)),
            ms=self.time,
            frequency=self.get(108),
            comparison=(
                "waiting",
                "within tolerance",
                "frequency mismatch",
                "band mismatch",
                "outside supported bands",
            )[self.get(142)],
            measured_khz=self.get(1),
            lamp_bits=self.m.led & 248,
            panel_page=self.get(254), panel_frame=self.get(253), panel_timeout=self.get(252)==10,
            buzzer_hz=self.get(179),
            last_atu_timeout_ms=self.get(1021),
            service_p0=(preview & 255) if preview & 65536 else None,
            service_bypass=bool(preview & 256),
            calibration=counter_fit.read(self),
            fine_ppm=self.prefs["fine_ppm"],
            raw_counter_khz=self.get(102),
            counter_step_khz=self.mult,
            counter_trim=self.prefs["counter_trim"],
            stock_timer_trim=int.from_bytes(
                self.snapshot[2][0x80D9:0x80DA], "little", signed=True
            ),
            cat_khz=self.get(35 + (self.get(41) & 1)),
            tolerance_khz=self.get(255),
            input=self.get(41) + 1,
            power=("LOW", "MID", "MAX")[self.get(118)],
            backlight=bool(self.get(119)),
            dtr=self.lines[2],
            rts=self.lines[3],
            scope=self.get(52) if (self.get(48) >> 8) & 255 == 12 else self.get(41) & 1,
            slot=(self.get(60) & 65535) - 1,
            antenna=self.m.report()["antenna"],
            pw_in_prot=not bool(self.m.port[0] & 0x4000),
            swr1_prot=not bool(self.m.port[0] & 0x8000),
            trip=self.get(115),
            manual=bool(self.get(116)),
            fault=self.m.report()["fault"],
            address=self.get(100),
            windows=self.get(84),
            generation=self.snapshot[1],
            notice=self.notice,
            display_ip=".".join(map(str, self.get(127).to_bytes(4, "big"))),
            rehearsal=dict(
                cal=self.get(124), saved=self.get(125), working=self.get(126)
            )
            if self.get(123)
            else None,
            model=self.pa.output if self.pa else None,
            protection=self.protection_history(),
            residual_w=round(self.rf_tail.watts, 3),
            overlap_count=sum(
                e["first_overlap"] is not None for e in self.rf_monitor.events
            ),
            PA=bool(self.m.report()["permit"] or self.p.report()["permit"]),
        )

    def display_bitmap(self):
        frame = self.get(134)
        if not frame:
            raise ValueError("no completed graphical frame")
        return bytes(self.m.u.mem_read(0x3000 + 1920 * (frame & 1), 1920))

    def apply_preferences(self):
        self.lcd_dark(self.prefs["dark"])
        self.put(
            177, 0 if self.prefs["fine_ppm"] is None else self.prefs["fine_ppm"] + 2048
        )
        self.put(107, self.prefs["counter_trim"] & 0xFFFFFFFF)
        self.put(255, self.prefs["tolerance"])
        self.put(168, self.prefs["tune_ms"])
        self.put(153, self.prefs["pc"])
        for side, mode in enumerate(self.prefs["radios"]):
            if not self.strict:
                self.p.c.put(SIM + 4 * (160 + side), mode)
        if self.strict:
            a,b=self.prefs["radios"]
            self.put(1015,(self.get(1015)&255)|0x10000|(int(self.timed_relays)<<17)|(a<<8)|(b<<11))
        for j in range(72):
            self.put(180 + j, self.prefs["levels"].get(str(j), -1) + 1)
        self.put(155, 1)
        self.view_key = None
        self.put(156, 0)

    def save_preferences(self, p):
        import preferences

        if not self.write or not self.idle() or self.get(137) or self.mode != "STANDBY":
            raise ValueError("Writable idle standby required")
        if self.loop_radio and p.get("radios") != self.prefs["radios"]:
            raise ValueError("Stop virtual radio before changing profiles")
        preferences.save(self.path, *self.snapshot[:2], p)
        self.prefs = p
        self.apply_preferences()

    def lcd_dark(self, dark):
        if type(dark) is not bool:
            raise ValueError("Expected a boolean")
        self.dark = dark
        self.put(152, dark)

    def attach_panel(self):
        from panel_bus import PanelBus
        if not self.m.panel_bus:
            self.m.panel_bus=PanelBus(self.m,int(os.environ.get("SPE_LCD_HZ",2457600)))

    def lcd_bitmap(self):
        return self.m.panel_bus.bitmap() if self.m.panel_bus else self.display_bitmap()

    def features_on(self, flags):
        if flags&1:
            self.attach_panel()
        self.features = flags
        self.put(133, flags)


class CombinedServer(Server):
    def consume(self, r, data):
        if self.mode is None:
            first = bytes(self.incoming) + data
            if len(first) < 8 and any(
                magic.startswith(first)
                for magic in (b"SPELAB3\n", b"SPELAB2\n", b"SPELAB1\n")
            ):
                self.incoming[:] = first
                return
            if first.startswith(b"SPELAB3\n"):
                if not r.enabled:
                    raise ConnectionError("replacement pair required")
                self.incoming.clear()
                r.features_on(3)
                super().consume(r, b"SPELAB2\n" + first[8:])
                self.pending[:4] = b"LAB3"
                return
        super().consume(r, data)

    def drop(self):
        if self.rig and hasattr(self.rig, "features_on"):
            self.rig.features_on(getattr(self.rig, "features", 0) & 1)
        super().drop()

    def record(self, r, q):
        i, n, old = r.snapshot[:3]
        bank, ant, slot = (q[k] for k in ("scope", "antenna", "slot"))
        if not all(type(x) == int for x in (bank, ant, slot)) or not (
            0 <= bank <= 1 and 1 <= ant <= 6 and any(row[4] == slot for row in SPANS[i])
        ):
            raise ValueError("unknown ATU route")
        a = (
            65536
            + 32768 * bank
            + (
                ant * 1024 + slot * 3
                if slot < 256
                else 8192 + ant * 2048 + 3 * (slot - 256)
            )
        )
        if transaction(r.path)[:3] != r.snapshot[:3]:
            raise ValueError("stale workspace")
        if q["action"] == "atu_store":
            if not (
                self.write
                and r.write
                and r.idle()
                and r.mode == "STANDBY"
                and type(q["generation"]) == int
                and q["generation"] == n
            ):
                raise ValueError("requires writable standby and current revision")
            v = q["record"]
            if (
                not isinstance(v, list)
                or len(v) != 3
                or not all(
                    type(x) == int and 0 <= x <= top
                    for x, top in zip(v, (127, 1023, 1))
                )
            ):
                raise ValueError("invalid relay settings")
            l, c, h = v
            data = bytes([l, c & 255, (c >> 8) | (h << 6)])
            if data != old[a : a + 3]:
                r.persist(old[:a] + data + old[a + 3 :])
                r.advance(70)
        l, c, h = r.snapshot[2][a : a + 3]
        return dict(
            generation=r.snapshot[1],
            address=a,
            record=[l, c + 256 * (h & 3), h >> 6] if l <= 127 and not h & 188 else None,
        )

    def request(self, r, q):
        action = q["action"]
        if (
            r.get(137)
            and action != "lab"
            and not (
                action == "control"
                and q.get("command") in ("ptt", "frequency", "fault")
            )
        ):
            raise ValueError("serial commit busy")
        if action in ("config_export", "config_preview", "config_restore"):
            import state_backup

            return state_backup.request(self, r, q, SPANS)
        if action in ("start_fit", "clear_fit"):
            if action == "start_fit" and (
                not r.idle() or r.mode != "STANDBY" or not r.p.port[5] & 4096
            ):
                raise ValueError("Start calibration in idle standby")
            if action == "start_fit":
                noisy = q.get("statistical", False)
                if type(noisy) != bool:
                    raise ValueError("Invalid estimator")
                r.clock = (
                    counter_fit.Clock(
                        q.get("offset", 0), q.get("slope", 0), q.get("jitter", 0)
                    )
                    if noisy
                    else None
                )
                r.put(172, 2 if noisy else 1)
            else:
                r.put(172, 3)
            r.advance(3)
            return counter_fit.read(r)
        if action == "lab":
            return r.info()
        if action == "stimulus":
            from dashboard import request

            return request(r, self, dict(q, generation=r.snapshot[1]))
        if action in ("atu_read", "atu_store"):
            return self.record(r, q)

        if action == "control":
            cmd = q["command"]
            if cmd in ("wake", "cancel_wake"):
                r.queue_wake(cmd == "cancel_wake")
            elif cmd == "reset":
                if r.mode not in ("FAULT", "OFF"):
                    raise ValueError("shutdown first")
                if r.strict and r.board_active and r.mode == "OFF":
                    r.standby_restart()
                else:
                    r.reset()
            elif cmd == "cancel":
                if r.mode == "TUNING":
                    r.panel_press(9)
            elif cmd == "ptt":
                if type(q["on"]) != bool:
                    raise ValueError("Expected on/off")
                if r.strict or r.board_status():
                    r.dual_ptt(1 + r.get(41) if q["on"] else 0, 1, 2)
                else:
                    r.p.port[5] = 0 if q["on"] else 4096
                r.advance(10)
            elif cmd == "selector_fault":
                if not r.strict or not r.pa or not r.pa.selector:
                    raise ValueError("Requires supervised strict mode")
                r.pa.selector.inject(q["fault"])
                r.advance(10)
            elif cmd == "cpu2":
                if type(q["alarm"]) is not bool or type(q["tach"]) is not int:
                    raise ValueError("Invalid alarm or tach mask")
                r.peer_board(
                    temperature=q["an0"],
                    module=q["an8"],
                    tach=q["tach"],
                    supply_alarm=q["alarm"],
                )
                r.advance(10)
            elif cmd == "pa":
                if r.board_status():
                    raise ValueError("Restart the virtual pair before changing the board fixture")
                from virtual_pa import VirtualPA

                if (
                    r.mode not in ("STANDBY", "OPERATE", "HOLD")
                    or r.get(37)
                    or not r.p.port[5] & 4096
                    or r.m.adc[2]
                ):
                    raise ValueError("Release PTT first")
                if type(q["on"]) != bool:
                    raise ValueError("Expected on/off")
                if r.strict and q["on"] and q.get("supervised") is not True:
                    raise ValueError("Enable CPU2 supply supervision for the strict peer")
                r.pa = (
                    VirtualPA(
                        catalog()[r.snapshot[0]]["name"],
                        q["drive"],
                        q["cooling"],
                        q["temp"],
                        supervised=q.get("supervised") is True,
                        discharge_ms=q.get("discharge_ms", 500),
                    )
                    if q["on"]
                    else None
                )
                r.apply_pins(0)
                if r.pa:
                    r.pa.bridge = q.get("comparators") is True
                r.thermal = None
                if not r.pa:
                    r.m.adc[2:8] = [0, 0, 0, 75, 480, 0]
            elif cmd == "rehearsal":
                if type(q["on"]) != bool or (
                    q["on"] and (not r.idle() or r.mode != "STANDBY")
                ):
                    raise ValueError("Requires an idle simulator and a boolean switch")
                # Separate virtual registers. Never change the session EEPROM.
                r.put(123, 0)
                sn = min(9999, int.from_bytes(r.snapshot[2][197:199], "little"))
                r.put(124, r.snapshot[2][196] if q["on"] else 0)
                r.put(125, sn if q["on"] else 0)
                r.put(126, sn if q["on"] else 0)
                r.put(123, q["on"])
            elif cmd == "inputs":
                if type(q["bits"]) != int or not 0 <= q["bits"] <= 7:
                    raise ValueError("Expected three input bits")
                r.put(121, q["bits"])
            elif cmd == "frequency":
                r.frequency(q["khz"])
            elif cmd == "fault":
                event = q["kind"]
                if event == "link":
                    from collections import deque

                    r.p.partner = SimpleNamespace(spi=deque(maxlen=1))
                elif event == "contact":
                    r.contacts.stuck.update(
                        ["L" + str(k) for k in range(7)]
                        + ["C" + str(k) for k in range(10)]
                    )
                elif event in ("drive_pulse", "swr_pulse", "both_pulse"):
                    # Both edges reach the virtual controller before CPU execution.
                    previous = r.forced
                    r.forced |= {"drive_pulse": 1, "swr_pulse": 2, "both_pulse": 3}[
                        event
                    ]
                    r.apply_pins()
                    r.forced = previous
                    r.apply_pins()
                elif event in ("protect", "drive", "swr", "release"):
                    r.forced = {"protect": 3, "drive": 1, "swr": 2, "release": 0}[event]
                    r.apply_pins()
                elif event in ("hot", "supply"):
                    r.pa = None
                    r.apply_pins(0)
                    r.m.adc[5 if event == "hot" else 6] = 500 if event == "hot" else 100
                else:
                    raise ValueError("Unknown virtual fault")
                r.advance(20)
            elif cmd == "load":
                if r.mode == "TUNING":
                    raise ValueError("stop the active tune first")
                z = complex(float(q["r"]), float(q["x"]))
                if not (0 < z.real < 10000 and abs(z.imag) < 10000):
                    raise ValueError("invalid load")
                r.load = z
            elif cmd == "carrier":
                r.carrier = bool(q["on"])
            else:
                key = {
                    "operate": 13,
                    "manual_save": 9,
                    "level": 11,
                    "l_minus": 5,
                    "l_plus": 6,
                    "c_minus": 7,
                    "c_plus": 8,
                    "display": 12,
                    "shutdown": 10,
                    "tune": 9,
                    "antenna": 4,
                    "input": 1,
                }[cmd]
                if key == 9 and ((cmd == "manual_save") != bool(r.get(116))):
                    raise ValueError(
                        "Select the matching automatic or manual tuning control"
                    )
                if key == 9 and not self.write:
                    raise ValueError("tune requires --write")
                r.panel_press(key)
            return r.info()
        if action in ("apply", "restore") and not r.idle():
            raise ValueError("standby required")
        return super().request(r, q)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    parser.add_argument(
        "--emergency",
        action="store_true",
        help="new workspace with only two separate journal pages",
    )
    parser.add_argument("--new", type=int, metavar="PROFILE")
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--port", type=int, default=17332)
    parser.add_argument("--graphics", action="store_true")
    parser.add_argument("--strict-peer", action="store_true")
    parser.add_argument("--framed-spi", action="store_true")
    parser.add_argument("--watchdog-ms",type=int,default=0,choices=(16,32,64,128))
    parser.add_argument("--software-reset", action="store_true",help="Use independent PIC32 software resets with --strict-peer")
    parser.add_argument(
        "--dark", action="store_true", help="Enable inverted graphical LCD"
    )
    parser.add_argument("--web-port", type=int, default=17333)
    from bridge import add_cat_ports, cat_ports
    add_cat_ports(parser)
    a = parser.parse_args()
    build(watch=True)
    if a.new is not None:
        new_workspace(a.workspace, a.new, a.emergency)
    elif a.emergency:
        parser.error("--emergency requires --new")
    if a.strict_peer:
        build(watch=True,strict=True)
    r = Unified(a.workspace, a.write,strict=a.strict_peer,software_reset=a.software_reset,watchdog_ms=a.watchdog_ms,framed_spi=a.framed_spi)
    if a.graphics or a.dark:
        r.features_on(1)
        if a.dark:
            r.lcd_dark(True)
    from dashboard import Web

    server = CombinedServer(a.port, a.write)
    web = Web(a.web_port) if a.web_port else None
    print(
        "LAB2 on loopback", a.port, "panel", web.host if web else "disabled", flush=True
    )
    try:
        serve(r, server, web=web, ports=cat_ports(a))
    except KeyboardInterrupt:
        pass

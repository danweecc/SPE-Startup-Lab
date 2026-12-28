"""Independent strict reset at a scheduler boundary. No device I/O."""

from settings import SIM, guest
from settings_lab import front_panel
from strict_peer import create_peer


def restart(r, cpu, *, interrupt=False, watchdog=False):
    """Interrupt a strict virtual transfer only on explicit request.

    A CPU reset leaves the EEPROM powered. Complete a page whose STOP
    has been accepted. Abandon any bus request that has not reached STOP.
    """
    writing = r.get(137) == 1
    interrupted = writing and interrupt
    if (
        cpu not in (1, 2)
        or not r.strict
        or r.transfer is not None
        or ((r.get(137) or r.saving) and not interrupted)
    ):
        raise ValueError("Requires a strict idle EEPROM bus without transfer fixture")
    i = r.snapshot[0]
    if interrupted:
        if (r.forced or r.auto_pins or r.m.adc[2] or r.get(37) or
                not (r.p.port[5] & 4096) or not (r.p.port[3] & 0x4000)):
            raise ValueError("Requires quiet, unkeyed recovery")
        r.p.spi.clear()
        r.m.spi.clear()
        if cpu == 1:
            recover_main(r)
    source = r.p if cpu==2 else r.m
    retained = bytes(source.u.mem_read(0x80,44)) if source.reset_sfr.triggered or watchdog else None
    if cpu == 2:
        old = r.p
        fresh = create_peer(i, retained=retained, wdt_reset=watchdog, seed=old.boot_seed if retained is not None else None)
        r.p = fresh
    else:
        old = r.m
        fresh = guest(i, r.snapshot[2] if interrupted else bytes(old.ee), strict=True, retained=retained, wdt_reset=watchdog)
        fresh.c.put(SIM + 244, 1)
        fresh.pot_bus = True
        fresh.pots[:] = old.pots
        fresh.i2c = old.i2c
        fresh.panel_contacts = old.panel_contacts
        r.m = fresh
        r.put(57, r.write)
        r.put(63, 1)
        r.put(1015, old.c.get(SIM + 4 * 1015))
        if retained is None or watchdog:
            import secrets
            r.put(131, secrets.randbits(32) or 1)
        r.put(133, getattr(r, "features", 0))
        if interrupted:
            from page_bus import Bus
            r.pages = Bus(r.path, *r.snapshot[:2])
            r.fields = front_panel.fields(r.snapshot)
            r.saving = None
            r.draft = None
            r.keyed_save = False
            r.notice = "CPU1 restarted. Read back configuration before retry."
        # A WDTO boot parks in FAULT before creating a settings menu.
        if not watchdog:
            front_panel.install(fresh, r.fields)
        r.pages.attach(fresh)
        r.apply_preferences()
        if getattr(r, "features", 0) & 1:
            r.attach_panel()
    if old.wdt_period:
        fresh.arm_watchdog(old.wdt_period // 36000)
    fresh.adc[:] = old.adc
    fresh.port.update(old.port)
    fresh.overrides.update(old.overrides)
    old.partner = None
    r.m.partner = r.p
    r.p.partner = r.m
    if interrupted and cpu == 1:
        r.recovery_failed = False

def recover_main(r):
    """Run the existing guest journal reader while the original CPU2 runs."""
    from page_bus import boot
    from settings import transaction

    def advance_peer():
        r.p.step(18000)
        r.time += 0.5
        if r.p.report()["permit"]:
            raise RuntimeError("Unexpected permit during recovery")

    def stimulus(m, bus, tick):
        advance_peer()
        m.port[0] = r.m.port[0]
        m.adc[2] = r.m.adc[2]

    r.recovery_failed = True
    r.p.partner = None
    r.m.partner = None
    if r.pages.pending:
        due, address, data = r.pages.pending
        now = r.m.now
        while now < due:
            advance_peer()
            now += 18000
        r.pages.program(address, data)
    r.pages.cut()
    r.snapshot = boot(r.path, transaction(r.path), stimulus=stimulus)


class InterruptedWord:
    """Hold one outgoing SPI2 word at a chosen edge until the sender resets.

    Complete words already queued at the receiver survive. A partial word is
    discarded on frame end. No bit slip or invented padding is delivered.
    """

    def __init__(self, sender, edges):
        if not 0 <= edges <= 32 or sender.partner is None:
            raise ValueError("Connected virtual sender and 0..32 edges required")
        self.sender = sender
        self.receiver = sender.partner
        self.edges = edges
        self.prefix = None
        self.delivered = 0
        self.blocked = 0
        sender.shift = self

    def send(self, value):
        if self.prefix is not None:
            self.blocked += 1
            return
        self.prefix = (value & 0xffffffff) >> (32 - self.edges)
        if self.edges == 32:
            self.receiver.spi.append(value)
            self.delivered += 1

    def end(self):
        self.sender.shift = None
        if self.prefix is None:
            raise RuntimeError("No SPI2 word started")

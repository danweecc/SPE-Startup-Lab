"""Independent strict reset at a scheduler boundary. No device I/O."""

from settings import SIM, guest
from settings_lab import front_panel
from strict_peer import create_peer


def restart(r, cpu):
    if (
        cpu not in (1, 2)
        or not r.strict
        or r.transfer is not None
        or r.get(137)
        or r.saving
    ):
        raise ValueError("Requires a strict idle EEPROM bus without transfer fixture")
    i = r.snapshot[0]
    if cpu == 2:
        old = r.p
        fresh = create_peer(i)
        r.p = fresh
    else:
        old = r.m
        fresh = guest(i, bytes(old.ee), strict=True)
        fresh.c.put(SIM + 244, 1)
        fresh.pot_bus = True
        fresh.pots[:] = old.pots
        fresh.i2c = old.i2c
        fresh.panel_contacts = old.panel_contacts
        r.m = fresh
        front_panel.install(fresh, r.fields)
        r.put(57, r.write)
        r.put(63, 1)
        r.put(1015, old.c.get(SIM + 4 * 1015))
        r.put(131, old.c.get(SIM + 4 * 131))
        r.put(133, getattr(r, "features", 0))
        r.pages.attach(fresh)
        r.apply_preferences()
        if getattr(r, "features", 0) & 1:
            r.attach_panel()
    fresh.adc[:] = old.adc
    fresh.port.update(old.port)
    fresh.overrides.update(old.overrides)
    old.partner = None
    r.m.partner = r.p
    r.p.partner = r.m

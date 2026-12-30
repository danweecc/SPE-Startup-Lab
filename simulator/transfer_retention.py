"""Resolve transfer controls as separate powered devices, preserving unknowns."""
from relay_bank import Contacts, Timing


class Transfer:
    """For a keyed start. Do not silently interpret an undriven pad as low."""
    def __init__(self, floating, timing=Timing(5, 3, .5), *, winding=None):
        if floating not in ('low', 'high'):
            raise ValueError('Choose an explicit floating-input hypothesis')
        self.floating = floating
        if winding is not None:
            from coil_driver import ElectricalContacts
            self.bank = ElectricalContacts(timing, winding, energized=True)
        else:
            self.bank = Contacts(timing)
        self.bank.actual.update({1: True, 2: True})
        self.bank.command.update(self.bank.actual)

    def sample(self, t, rd6, output):
        if rd6 not in ('H','L','Z','?','X') or output not in (0,1):
            raise ValueError('Expected pad level and driven expander bit')
        self.bank.advance(t)
        kin = rd6 == 'H' if rd6 in ('H','L') else self.floating == 'high'
        self.bank.set(t, 2, kin)
        self.bank.set(t, 1, output)

    def first(self, line):
        return next((t for t, key, value in self.bank.history
                     if key == line and not value), None)

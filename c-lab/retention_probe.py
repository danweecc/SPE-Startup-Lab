"""Independent CPU1 reset with external +5 V and relay rails maintained."""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from active_faults import keyed
from transfer_retention import Transfer


def trial(i, electrical=False):
    from coil_driver import Winding
    r = keyed(i,register_timing=electrical)
    bus = r.m.i2c
    saved = bytes(r.m.ee)
    assert r.pad(1,3,6) == 'H' and r.contacts() == 3
    cases = [Transfer(level,winding=Winding() if electrical else None) for level in ('low','high')]
    r.rail(1,0)
    first_driven = first_inhibit = changed = None
    z = 0
    start = bus.word(33)
    for n in range(161):
        t = n / 2
        if n == 40:
            r.rail(1,3300)
        assert r.m.i2c is bus
        rd6 = r.pad(1,3,6)
        z += int(rd6 == 'Z')
        if rd6 in ('L','H') and first_driven is None:
            first_driven = t
        if all(r.pad(2,1,k) == 'H' for k in (14,15)) and first_inhibit is None:
            first_inhibit = t
        assert not bus.chips[33].reg[0] & 128
        output = bus.word(33) >> 7 & 1
        if not output and changed is None:
            changed = t
        for device in cases:
            device.sample(t, rd6, output)
        if n < 160:
            r.advance(1, recover=True)
    assert bytes(r.m.ee) == saved and z and first_driven is not None
    return [i, r.profile.name, hex(start), hex(bus.word(33)), z, first_driven,
            first_inhibit, changed, cases[0].first(1), *(c.first(2) for c in cases)]


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    with ProcessPoolExecutor(5) as pool, open(sys.argv[1], 'w', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow('id build before after z_samples driven_ms inhibit_ms kout_low_ms k15_edge_ms k3_float_low_ms k3_float_high_ms'.split())
        for row in pool.map(trial,range(37),['--electrical' in sys.argv]*37):
            w.writerow(row)
            f.flush()

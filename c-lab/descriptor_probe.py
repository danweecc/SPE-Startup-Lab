"""Offline cold reset qualification using unchanged application images."""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor

from autonomous import Pair, catalog


def run(i):
    r = Pair(i, cold=True, journal=True, seeds=(101, 202))
    r.advance(350)
    images = r.images
    baseline = bytes(r.m.ee)
    assert baseline == r.base and not r.m.changes
    for side in (1, 2):
        r.reset_cpu(side, independent=True)
    r.advance(350)
    assert r.images == images and not r.contacts() and r.get(60)
    assert not r.m.report()['fault'] and not r.p.report()['fault']
    assert bytes(r.m.ee) == baseline and not r.m.changes
    results = [r.m.report()['state']]
    # Negative control: remove only the virtual descriptor signature. No
    # executable bytes are changed. These are in-memory images only.
    for side in (1, 2):
        bad = list(images)
        guest = bytearray(bad[side-1])
        guest[0x1f00:0x1f04] = bytes(4)
        bad[side-1] = bytes(guest)
        r.images = tuple(bad)
        for cpu in (1, 2):
            r.reset_cpu(cpu, independent=True)
        r.advance(350)
        fault = (r.m, r.p)[side-1].report()['fault']
        assert fault and not r.contacts() and r.m.lines[5] & 2, (i, side, fault)
        assert r.p.lines[1] & 0xc000 == 0xc000
        assert not r.m.changes and bytes(r.m.ee) == baseline
        results.append(fault)
    return [i, catalog()[i]['name'], *results]


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    with ProcessPoolExecutor(5) as pool, open(sys.argv[1], 'w', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow('id build restart_state missing_cpu1_fault missing_cpu2_fault'.split())
        w.writerows(pool.map(run, range(37)))

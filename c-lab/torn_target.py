"""Simulate an interrupted ATU page using two mixed old/new byte patterns."""
from concurrent.futures import ProcessPoolExecutor
import csv
import sys
from autonomous import Pair
from serial_config import Link, Local


def trial(i):
    pair = Pair(i, cold=True, journal=True)
    pair.advance(350)
    link = Link(Local(pair))
    packed = bytearray(link.read())
    at = link.fields
    packed[at:at+3] = bytes([3, 4, 1])
    storage = pair.m.storage
    service = storage.service
    cuts = []

    def capture(chip):
        pending = storage.pending
        if pending:
            _, address, data = pending
            prior = bytes(chip.ee[address:address+len(data)])
        service(chip)
        if not pending or storage.pending or 0xc000 <= address < 0xe900:
            return
        diff = [j for j, (a,b) in enumerate(zip(prior, data)) if a != b]
        if len(diff) < 2:
            return
        for indices in (diff[:1], diff[1:]):
            partial = bytearray(chip.ee)
            for j in indices:
                partial[address+j] = prior[j]
            cuts.append((address, len(diff), bytes(partial)))

    storage.service = capture
    try:
        link.upload(packed)
    finally:
        storage.service = service
    assert len(cuts) == 2, (i, len(cuts))
    for address, count, image in cuts:
        assert image != pair.base
        restarted = Pair(i, cold=True, journal=True, restart=image)
        restarted.advance(600)
        assert not restarted.m.report()['fault'] and restarted.get(139) == 2
        assert not restarted.contacts() and restarted.m.lines[5] & 2
        for part in (slice(None,0xc000), slice(0xe900,None)):
            assert restarted.m.ee[part] == pair.base[part], (i, address, count)
    return i, hex(address), count, len(cuts)


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    with ProcessPoolExecutor(5) as pool, open(sys.argv[1], 'w', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow('id page changed_bytes recovered'.split())
        for row in pool.map(trial, range(37)):
            w.writerow(row)
            f.flush()

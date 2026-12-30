"""Bounded virtual journal failure scenarios. Preserve every byte on corruption."""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from autonomous import Pair
from serial_config import Link, Local


def trial(i):
    pair = Pair(i, cold=True, journal=True)
    pair.advance(350)
    link = Link(Local(pair))
    packed = bytearray(link.read())
    packed[link.fields:link.fields+3] = bytes([3,4,1])
    service = pair.m.storage.service
    cuts = {}

    def capture(chip):
        pending = chip.storage.pending
        service(chip)
        if pending and not chip.storage.pending:
            _, addr, data = pending
            if addr == 0xc040 and data == bytes(64):
                cuts['armed'] = bytes(chip.ee)
            if addr == 0x10400:
                cuts['target'] = bytes(chip.ee)

    pair.m.storage.service = capture
    try:
        link.upload(packed)
    finally:
        pair.m.storage.service = service
    results = [i]
    for kind in ('partial_arm','partial_clear','header','backup'):
        img = bytearray(cuts['armed' if kind == 'partial_arm' else 'target'])
        if kind == 'partial_arm':
            img[0xc041:0xc080] = bytes([255])*63
        if kind == 'partial_clear':
            img[0xc040:0xc07f] = bytes([255])*63
        if kind == 'header':
            img[0xc000+62] ^= 1
        if kind == 'backup':
            pages = [j for j in range(128) if img[0xc008+j//8] & (1<<(j%8))]
            assert len(pages) == 1
            img[0xc080+64*pages[0]] ^= 1
        x = Pair(i, cold=True, journal=True, restart=bytes(img))
        x.advance(400)
        state = x.get(139)
        assert not x.contacts() and x.m.lines[5]&2
        if kind in ('header','backup'):
            assert bytes(x.m.ee) == bytes(img) and not x.m.changes, (i, kind)
            assert state == 3, (i,kind,state)
        else:
            assert state == 2 and not x.m.report()['fault']
            assert x.m.ee[:0xc000] == pair.base[:0xc000] and x.m.ee[0xe900:] == pair.base[0xe900:]
        results.extend([state,x.m.report()['fault']])
    return results


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Assertions required')
    with ProcessPoolExecutor(4) as pool, open(sys.argv[1], 'w', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow('id arm arm_fault clear clear_fault header header_fault backup backup_fault'.split())
        for row in pool.map(trial, range(37)):
            w.writerow(row)
            f.flush()

"""Paired stock CAT polling and board readback. The configured radio is virtual."""
import argparse
import csv
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from continuous import BASE, IO
from board_profiles import profile
from fidelity_run import ROOT, Recorder, resolve, save
from flash import load, stock_catalog
from rx28 import configured


def poll(job):
    row, path = job
    r = configured((row['id'], row['name'], *load(path)), cat=True, tuner=True)
    m, p = r.m, r.p
    # Original menu saves distinguish early/late radio numbering. Strip the
    # option bit so both ports request basic polling. Stock-only additions
    # use the early numbering as a hypothesis, not a validated CAT profile.
    with (ROOT/'evidence/cat-saves.csv').open() as f:
        code = next((int(x['block'][:2], 16) & 127 for x in csv.DictReader(f)
                     if x['file'] == row['name'] and x['radio'] == 'KENWOOD'), 2)
    for addr in (0x8029, 0x8044):
        m.ee[addr] = code
    m.adc[5] = p.adc[0] = p.adc[8] = 75
    h = Recorder(p)
    h.phase = 'cat'
    with r.cores(False):
        r.advance(3200)
    h.close()
    board = profile(r)
    rows = []
    for ch, offset in enumerate((0x6020, 0x6220)):
        key = 'cat', offset, 4, 'W'
        if h.count[key]:
            assert h.count[key] == len(p.tx[ch])
            rows.append([row['id'], 2, hex(offset), 4, 'W', 'cat',
                         hex(h.sites[key]-BASE), h.count[key]])
    return rows, [row['id'], row['name'], board['model'], board['path'], board['fan'], code,
                  hex(m.c.get(IO+0x86040) & 65535), hex(p.c.get(IO+0x2800)),
                  hex(p.c.get(IO+0x3200)), *(len(s) for s in p.tx),
                  *(bytes(s).count(b'IF;') for s in p.tx)]


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('out', type=Path)
    ap.add_argument('--library', type=Path, required=True)
    ap.add_argument('--workers', type=int, default=4)
    args = ap.parse_args()
    if not __debug__:
        ap.error('Assertions required')
    os.environ['SPE_FAST'] = 'native'
    jobs = [(r, resolve(r, [ROOT/'firmware', args.library])) for r in stock_catalog()]
    with ProcessPoolExecutor(args.workers) as pool:
        packets, boards = zip(*pool.map(poll, jobs))
    save(args.out/'cat.csv', 'id cpu offset size op phase pc hits',
         (s for rows in packets for s in rows))
    save(args.out/'boards.csv', 'id build model filter fan code tris1b ic5con2 oc2con2 tx1 tx2 if1 if2', boards)

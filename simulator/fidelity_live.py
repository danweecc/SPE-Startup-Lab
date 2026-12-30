"""Additional paired stock workloads for the 45-label audit. Virtual I/O only."""
import argparse
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from types import SimpleNamespace

from continuous import BASE
from fidelity_run import Recorder, ROOT, resolve, save
from flash import load, stock_catalog
from rx28 import configured
from timed_io import TimedIO


def exercise(job):
    row, path = job
    r = configured((row['id'], row['name'], *load(path)), cat=False, tuner=True)
    m, p = r.m, r.p
    m.adc[5] = p.adc[0] = p.adc[8] = 75
    with r.cores(False):
        p.adc[1:3] = [500, 532 if row['name'].endswith(('pk4','pk5')) else 20]
        r.advance(2800)
        if 'CAT NONE' in ' '.join(m.screen()):
            r.advance(9000)
    # Narrow observation windows. Keep stock scheduling and interrupt masks.
    observers = [Recorder(m), Recorder(p)]
    capture = TimedIO(p, r.time)
    with r.cores(False):
        for h in observers:
            h.phase = 'edges'
        for j in range(9):
            capture.edge(j % 3 != 1, (100, 350, 1100)[j % 3])
            r.step()
        for h in observers:
            h.phase = 'serial'
        r.send(bytes.fromhex('5555555555018080'), 0)
        r.advance(r.time + 150)
        for h in observers:
            h.phase = 'counter'
        q = SimpleNamespace(khz=7140, forward=False, drive=False)
        q.update = lambda rig: rig.board.inject(q)
        r.plant = q
        r.board.counter = True
        r.press(13)
        r.advance(r.time + 800)
        r.setptt(1)
        m.adc[:5] = [180, 8, 180, 8, 100]
        m.adc[8] = 180
        r.advance(r.time + 160)
        q.forward = q.drive = True
        r.delta = 3600
        r.advance(r.time + 700)
        q.forward = q.drive = False
        r.setptt(0)
    rows = []
    for cpu, h in enumerate(observers, 1):
        h.close()
        for key, hits in sorted(h.count.items()):
            phase, k, size, op = key
            if k in (0x2810, 0xc10, 0x6020, 0x6220, 0x5000, 0x5010, 0x5060):
                rows.append([row['id'], cpu, hex(k), size, op, phase,
                             hex(h.sites[key]-BASE), hits])
    return rows


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('out', type=Path)
    ap.add_argument('--library', type=Path, required=True)
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--ids', nargs='+', type=int)
    args = ap.parse_args()
    if not __debug__:
        ap.error('Assertions required')
    os.environ['SPE_FAST'] = 'native'
    jobs = [(r, resolve(r, [ROOT/'firmware', args.library]))
            for r in stock_catalog() if not args.ids or r['id'] in args.ids]
    with ProcessPoolExecutor(args.workers) as pool:
        save(args.out, 'id cpu offset size op phase pc hits',
             (s for rows in pool.map(exercise, jobs) for s in rows))

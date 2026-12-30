"""Repeated comparator stimuli on a virtual keyed amplifier. No live transport."""
import argparse
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from bias_path import bias_path
from checkpoint import Checkpoint
from comparators import Comparators, DRIVE
from drive_delay import keyed
from fidelity_run import ROOT, resolve, save
from flash import stock_catalog


def boundary(task):
    i, name, _ = task
    r, timer, fault = keyed(task)
    m = r.m
    cp = Checkpoint(r)
    rows = []
    clear = 0
    for offset in (None, -1, 0, 1):
        cp.restore()
        gap = 0 if offset is None else clear + offset
        events = {}
        peak = 0
        with r.cores(False):
            for tick in range(200 if offset is None else 3600):
                ms = (tick + 1) / 2
                on = tick < 80 if offset is None else (tick // 2) % (40 + gap) < 40
                if on:
                    r.board.faults.add(DRIVE)
                else:
                    r.board.faults.discard(DRIVE)
                r.step()
                peak = max(peak, m.c.get(timer) & 65535)
                if offset is None and tick >= 80:
                    clear = max(clear, m.c.get(timer - 2) & 65535)
                if m.c.get(fault) & 2:
                    events.setdefault('fault', ms)
                if m.lines[5] & 2:
                    events.setdefault('rf1', ms)
                    break
        assert clear > 1 and peak
        if offset is not None:
            rows.append([i, name, peak, clear, gap, events.get('fault',''), events.get('rf1','')])
    print(i, clear, [row[-1] for row in rows], flush=True)
    return rows


def run(task):
    i, name, _ = task
    rig, timer, fault = keyed(task)
    m = rig.m
    cp = Checkpoint(rig)
    rows = []
    for width, gap in [(40, 0), (40, 1), (40, 5), (40, 9), (40, 10),
                       (40, 11), (40, 20), (5, 5), (5, 20)]:
        cp.restore()
        model = Comparators()
        events = {}
        peak = trips = 0
        last = False
        returns = [0, 0, 0]
        positive = [True]*3
        quiet = 0
        with rig.cores(False):
            for tick in range(3600):
                ms = (tick + 1) / 2
                raw = tick < 3000 and (tick // 2) % (width + gap) < width
                trips += int(raw and not last)
                last = raw
                pins = model.step(.5, True, True, 90 if raw else 0, 1)
                if DRIVE in pins:
                    rig.board.faults.add(DRIVE)
                else:
                    rig.board.faults.discard(DRIVE)
                rig.step()
                assert bool(m.pins(0) & 16384) != raw
                peak = max(peak, m.c.get(timer) & 65535)
                if m.c.get(fault) & 2:
                    events.setdefault('fault', ms)
                inhibit = bool(m.lines[5] & 2)
                if inhibit:
                    events.setdefault('rf1', ms)
                quiet = 0 if model.inhibit else quiet + .5
                for j, hold in enumerate((0, 5, 20)):
                    active = bias_path(not inhibit, model.inhibit or quiet <= hold, 50).positive
                    if tick < 3000 and active and not positive[j]:
                        returns[j] += 1
                    positive[j] = active
        assert peak
        rows.append([i, name, width, gap, trips, peak, events.get('fault',''),
                     events.get('rf1',''), *returns, int(inhibit)])
    print(i, [r[7] for r in rows], flush=True)
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--library', type=Path, action='append', default=[])
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--ids', type=int, nargs='+')
    parser.add_argument('--boundary', action='store_true')
    args = parser.parse_args()
    if not __debug__:
        parser.error('Enable assertions')
    os.environ['SPE_FAST'] = 'native'
    jobs = [(a['id'], a['name'], resolve(a, [ROOT/'firmware', *args.library]))
            for a in stock_catalog() if not args.ids or a['id'] in args.ids]
    with ProcessPoolExecutor(args.workers) as pool:
        rows = [row for result in pool.map(boundary if args.boundary else run, jobs) for row in result]
    if args.boundary:
        save(args.out, 'id name timer_peak clear_ms gap_ms fault_ms rf1_ms', rows)
    else:
        save(args.out, 'id name width_ms gap_ms pulses timer_peak fault_ms rf1_ms '
         'returns_0ms returns_5ms returns_20ms final_rf1', rows)

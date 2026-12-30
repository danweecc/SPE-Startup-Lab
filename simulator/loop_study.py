"""Closed-loop sensitivity on keyed stock pairs. Fixed supply and virtual drives."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from math import sqrt
import os
from pathlib import Path

from bias_loop import BiasLoop
from checkpoint import Checkpoint
from comparators import Comparators
from drive_delay import keyed
from fidelity_run import ROOT, resolve, save
from flash import stock_catalog
from plant import counts


def run(task):
    i, name, _ = task
    rig, timer, fault = keyed(task)
    m = rig.m
    cp = Checkpoint(rig)
    rows = []
    for case, drive, ratio, hold, delay in [
        ('match', 5, 1, .5, 0), ('drive', 90, 1, .5, 0),
        ('swr', 5, 3, .5, 0), ('filtered', 5, 3, .5, .25),
        ('held', 5, 3, 5, .25), ('long', 5, 3, 20, .25), ('slow', 5, 3, 20, 0),
        ('rising', 5, 3, .5, .25), ('rising_pin', 5, 3, .5, 0),
    ]:
        cp.restore()
        model = BiasLoop(hold_ms=hold, pin_ms=delay)
        model.amplitude = int(not case.startswith("rising"))
        model.above = bool(model.amplitude)
        detector = Comparators()
        marks = {}
        reports = cycles = 0
        above = model.above
        with rig.cores(False):
            for tick in range(2600):
                # Normalized PA bridge. 12.96 virtual W reproduces the
                # keyed checkpoint's 180-count forward reading.
                permit = not m.lines[5] & 2
                power = model.step(.5, detector, drive, 12.96, ratio, permit)
                m.adc[:2] = counts(50*ratio, power)
                m.adc[2:4] = counts(50*ratio, power)
                m.adc[4] = round(100*sqrt(drive/5))
                rig.board.faults.difference_update(('Drive trip','SWR trip'))
                rig.board.faults.update(model.pins)
                reports += int(bool(model.pins))
                cycles += int(not above and power >= 1)
                above = power >= 1
                rig.step()
                ms = (tick+1)/2
                if m.c.get(fault) & 3:
                    marks.setdefault('fault', ms)
                    marks.setdefault('mask', m.c.get(fault) & 3)
                if m.lines[5] & 2:
                    marks.setdefault('rf1', ms)
                    break
        rows.append([i, name, case, hold, delay, ms, model.trips, model.returns,
                     model.crossings, cycles, reports, *(marks.get(k,'') for k in ('mask','fault','rf1'))])
    print(i, [x[6:] for x in rows], flush=True)
    return rows


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('out', type=Path)
    ap.add_argument('--library', type=Path, action='append', default=[])
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--ids', type=int, nargs='+')
    args = ap.parse_args()
    if not __debug__:
        ap.error('Enable assertions')
    os.environ['SPE_FAST'] = 'native'
    jobs = [(r['id'], r['name'], resolve(r, [ROOT/'firmware', *args.library]))
            for r in stock_catalog() if not args.ids or r['id'] in args.ids]
    with ProcessPoolExecutor(args.workers) as pool:
        rows = [row for result in pool.map(run, jobs) for row in result]
    save(args.out, 'id name case hold_ms filter_ms elapsed_ms cuts releases '
         'crossings averaged_crossings pin_samples fault_mask fault_ms rf1_ms', rows)

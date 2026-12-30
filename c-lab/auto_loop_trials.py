"""AUTO CPU1 feedback tests. No EEPROM or host peripherals."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
from pathlib import Path

from autonomous import Pair
from bias_loop import BiasLoop
from comparators import Comparators, DRIVE, SWR
from plant import counts


def run(i):
    rows = []
    for case, drive, ratio, delay in (
            ("match", 5, 1, 0), ("drive", 90, 1, 0),
            ("swr", 5, 3, 0), ("filtered", 5, 3, .25),
            ("rising", 5, 3, .25), ("rising_pin", 5, 3, 0),
            ("one_bridge", 5, 1, 0), ("benign", 5, 1, 0),
            ("brief", 5, 1, 0)):
        r = Pair(i, cold=True)
        r.advance(320)
        r.key(13)
        r.advance(30)
        level = r.get(960)
        r.p.adc[1] = round(r.profile.decivolts[level-1]/.782)
        r.advance(200)
        r.p.port[5] = 0
        r.advance(140)
        assert r.contacts() == 3 and not r.m.lines[5] & 2, i
        model = BiasLoop(pin_ms=delay)
        model.amplitude = int(not case.startswith("rising"))
        model.above = bool(model.amplitude)
        detector = Comparators()
        first = ''
        m = r.m
        for tick in range(260):
            power = model.step(.5, detector, drive, 12.96, ratio, not m.lines[5] & 2)
            m.adc[:2] = counts(50*ratio, power)
            m.adc[2:4] = m.adc[:2]
            if case in ("one_bridge", "benign", "brief"):
                # Independent negative controls, all below the primary floor.
                m.adc[:4] = [19, 10, 19, 1] if case=="one_bridge" else (
                    [19, 10, 19, 10] if case=="brief" and tick<4 else [19, 5, 19, 5])
            m.adc[4] = round(100*(drive/5)**.5)
            m.port[0] |= 0xc000
            if DRIVE in model.pins:
                m.port[0] &= ~16384
            if SWR in model.pins:
                m.port[0] &= ~32768
            r.advance(1)
            if m.lines[5] & 2 and first == '':
                first = (tick+1)/2
            if first != '':
                assert m.lines[5] & 2
        assert not m.changes
        rows.append([i, case, first, model.trips, model.crossings, *r.comparator_counts(),
                     r.m.report()['fault']])
    print(rows, flush=True)
    return rows


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--ids', type=int, nargs='+')
    args = parser.parse_args()
    if not __debug__:
        parser.error("enable assertions")
    with ProcessPoolExecutor(args.workers) as pool:
        rows = [row for result in pool.map(run, args.ids or range(37)) for row in result]
    with args.out.open('w', newline='') as f:
        csv.writer(f, lineterminator='\n').writerows([
            ['id','case','rf1_ms','cuts','crossings','drive','swr','repeat','fault'], *rows])

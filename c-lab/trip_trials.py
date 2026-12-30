"""Offline AUTO comparator counts, quiet gating, and host restart persistence."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
from pathlib import Path
from tempfile import TemporaryDirectory

from autonomous import Pair
from restart_store import RestartStore


def trial(i):
    result = []
    with TemporaryDirectory() as folder:
        def open_pair():
            store = RestartStore(Path(folder)/'fixture', i, 'trial')
            return Pair(i, cold=True, store=store)

        for pulses in (1, 3):
            r = open_pair()
            r.advance(320)
            initial = (0, 0, 0) if pulses == 1 else (1, 0, 0)
            assert r.comparator_counts() == initial
            r.key(13)
            r.advance(30)
            level = r.get(960)
            r.p.adc[1] = round(r.profile.decivolts[level-1]/.782)
            r.advance(200)
            r.p.port[5] = 0
            r.advance(140)
            assert r.contacts() == 3 and not r.m.lines[5] & 2, i
            for j in range(pulses):
                r.m.port[0] &= ~16384
                r.advance(8)
                assert r.m.report()['fault'] and r.m.lines[5] & 2
                r.m.port[0] |= 0xc000
                r.advance(8)
            r.p.port[5] = 4096
            for n in range(1000):
                r.advance(1)
                assert r.m.lines[5] & 2
                if not r.m.report()['fault']:
                    break
            elapsed = (n+1)/2
            counts = (1, 0, 0) if pulses == 1 else (4, 0, 2)
            assert r.comparator_counts() == counts
            assert not r.m.changes and r.get(110) == 1, (i, r.get(110), r.m.report())
            assert (50 if pulses == 1 else 250) <= elapsed < 500
            r.reset_cpu(1, independent=True)
            r.advance(30)
            assert r.comparator_counts() == counts
            result.append([i, pulses, elapsed, *counts])
        r = open_pair()
        r.advance(320)
        assert r.comparator_counts() == (4, 0, 2) and not r.m.changes
        # A combined hardware report must stay locked even after release.
        r.m.port[0] &= ~0xc000
        r.advance(8)
        r.m.port[0] |= 0xc000
        r.advance(540)
        assert r.get(115)==3 and r.m.report()['fault'] and r.m.lines[5]&2
        assert r.comparator_counts() == (5, 1, 3)
        assert RestartStore(Path(folder)/'fixture', i, 'trial').totals == (5, 1, 3)
    print(i, result, flush=True)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args()
    if not __debug__:
        parser.error("enable assertions")
    with ProcessPoolExecutor(args.workers) as pool:
        rows = [row for result in pool.map(trial, range(37)) for row in result]
    with args.out.open('w', newline='') as f:
        csv.writer(f, lineterminator='\n').writerows([
            ['id','pulses','release_ms','drive_total','swr_total','repeat_total'], *rows])

"""Cross-check timer immediates against measured stock recovery windows."""
import argparse
import csv
from pathlib import Path
from fidelity_run import ROOT, resolve, save
from flash import load, stock_catalog
from fw import dis


def locate(z, start, end, ticks):
    candidates = []
    for pc in range(start, end, 4):
        op = z.get(pc, '')
        if op.startswith('addiu ') and ', $zero, ' in op and int(op.split()[-1], 0) == ticks:
            candidates.append(pc)
    if len(candidates) != 1:
        raise ValueError((hex(start), ticks, candidates))
    return candidates[0]


def study(roots):
    directory = ROOT/'hardware'/'response-study'
    with (directory/'boundary.csv').open() as f:
        timers = {x['name']: x for x in csv.DictReader(f)}
    with (directory/'drive.csv').open() as f:
        starts = {x['name']: int(x['read_pc'], 16) for x in csv.DictReader(f) if x['read_pc']}
    for entry in stock_catalog():
        name = entry['name']
        z = dis(load(resolve(entry, roots))[0])
        start = starts[name]
        active, clear = [int(timers[name][k]) for k in ('timer_peak','clear_ms')]
        lo, hi = (start, start+0x54) if active >= 500 else (start-0x8c, start-0x70)
        arm = locate(z, lo, hi, active)
        release = locate(z, lo, hi, clear)
        yield [entry['id'], name, hex(start), active, hex(arm), clear, hex(release)]


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--library', type=Path, action='append', default=[])
    args = parser.parse_args()
    rows = list(study([ROOT/'firmware', *args.library]))
    save(args.out, 'id name porta_pc qualify_ms qualify_pc clear_ms clear_pc', rows)

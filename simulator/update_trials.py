"""Interruption at every package page and boot of committed stock pairs."""
import argparse
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
import os
from pathlib import Path

from application_update import Update
from fidelity_run import ROOT, resolve, save
from flash import Pair, PAGE, load, stock_catalog
from rx28 import configured


def trial(task):
    i, name, path, base = task
    pair = Pair(load(base))
    package = path.read_bytes()
    update = Update(pair, package)
    cuts = 0
    for index in range(len(update.order)):
        for count in (0, PAGE//2, PAGE):
            assert not update.program(cut=(index, count))
            try:
                update.application()
            except ValueError:
                pass
            else:
                raise AssertionError("interrupted pair admitted")
            snapshot = [bytes(c.pf) for c in pair.chips]
            assert update.program()
            update.application()
            for chip, contents in zip(pair.chips, snapshot):
                chip.pf[:] = contents
            assert update.program(rollback=True)
            update.verify(update.before)
            cuts += 1
    assert update.program()
    a, b = update.application()
    rig = configured((i, name, a, b), cat=False, tuner=True)
    rig.m.adc[5] = rig.p.adc[0] = rig.p.adc[8] = 75
    with rig.cores(False):
        rig.advance(3000)
        if 'CAT NONE' in ' '.join(rig.m.screen()):
            rig.advance(9000)
        assert 'Standby' in ' '.join(rig.m.screen())
        rig.command(128)
        rig.advance(rig.time+350)
    assert len(rig.m.tx[1]) == 371
    row = [i, name, base.name, len(update.order), cuts, cuts, cuts, len(rig.m.tx[1])]
    print(row, flush=True)
    return row


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--library', type=Path, action='append', default=[])
    parser.add_argument('--workers', type=int, default=4)
    args = parser.parse_args()
    if not __debug__:
        parser.error('Enable assertions')
    os.environ['SPE_FAST'] = 'native'
    catalog = stock_catalog()
    paths = {x['name']: resolve(x, [ROOT/'firmware', *args.library]) for x in catalog}
    jobs = []
    for entry in catalog:
        name = entry['name']
        family = sorted([n for n in paths if n[-4:] == name[-4:]],
                        key=lambda n: (datetime.strptime(n[:8], '%d_%m_%y'), n))
        previous = family[max(0, family.index(name)-1)]
        jobs.append((entry['id'], name, paths[name], paths[previous]))
    with ProcessPoolExecutor(args.workers) as pool:
        rows = list(pool.map(trial, jobs))
    save(args.out, 'id name source pages cuts resumed rolled_back reply_bytes', rows)

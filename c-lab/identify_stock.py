"""Read-only automatic profile selection from two private guest images and virtual EEPROM."""
from concurrent.futures import ProcessPoolExecutor
import argparse
from pathlib import Path
from auto_board import board
from autonomous import Pair
from fidelity_run import ROOT, resolve, save
from flash import load, stock_catalog


def run(task):
    row, path = task
    i = row['id']
    images = load(path)
    cases = []
    if i < 37:
        b = board(i)
        for identity, _, _ in b.revisions:
            cases.append((identity,b.fixture(identity)))
    cases.append((-1,bytes([255])*262144))
    results = []
    for identity, image in cases:
        expected = identity not in (-1,255)
        try:
            r = Pair.from_stock(images,image)
        except ValueError as e:
            if expected or 'No unique AUTO' not in str(e):
                raise
            results.append([i,row['name'],identity,'declined','',''])
            continue
        assert expected and r.profile.index == i and r.m.storage.write_protected
        r.advance(350)
        assert bytes(r.m.ee) == image and not r.m.changes and not r.contacts()
        results.append([i,row['name'],identity,r.profile.model,r.m.report()['fault'],r.p.report()['fault']])
    return results


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('out',type=Path)
    ap.add_argument('--library',type=Path,required=True)
    args = ap.parse_args()
    if not __debug__: ap.error('Assertions required')
    jobs = [(r,resolve(r,[ROOT/'firmware',args.library])) for r in stock_catalog()]
    with ProcessPoolExecutor(4) as pool:
        save(args.out,'id build identity profile fault1 fault2',
             (row for rows in pool.map(run,jobs) for row in rows))

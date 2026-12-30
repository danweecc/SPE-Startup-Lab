"""Force a provisioned guest to validate EEPROM without host-side selection."""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from auto_board import board
from autonomous import Pair


def run(i):
    b = board(i)
    cases = [(x[0],'revision') for x in b.revisions] + [(255,'erased')]
    if i in (7,8,12,32,13,33):
        other = {7:8,8:7,12:32,32:12,13:33,33:13}[i]
        cases.append((board(other).identity,'sibling'))
    rows = []
    for value, kind in cases:
        image = bytearray(b.fixture())
        image[b.identity_address] = value
        r = Pair(i, cold=True, readonly_image=image)
        r.advance(350)
        fault = r.m.report()['fault']
        assert bool(fault & 16) == (value == 255 or kind == 'sibling'), (i,value,fault)
        assert not r.contacts() and r.m.lines[5]&2 and r.p.lines[1]&0xc000 == 0xc000
        assert not r.m.changes and bytes(r.m.ee) == image
        rows.append([i,kind,value,fault,r.m.report()['state']])
    return rows


if __name__ == '__main__':
    if not __debug__: raise RuntimeError('Assertions required')
    with ProcessPoolExecutor(5) as pool, open(sys.argv[1],'w',newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow('id case code fault state'.split())
        for rows in pool.map(run,range(37)):
            w.writerows(rows)
            f.flush()

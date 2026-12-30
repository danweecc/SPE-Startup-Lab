"""Recheck v0.26.0 edge cases. Firmware never sees the exhaustive reference."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from itertools import product
import csv
import sys
from efhw_points import points, replacement, FIELDS
from plant import network, swr

EDGES = (52649,52660,53038,53050,53062,53073)
CONTROLS = (7006,29143,50100)


def optimum(task):
    f,z=task
    best,l,c,h=min((swr(network(f,z,l,c,h)),l,c,h)
                   for l,c,h in product(range(128),range(1024),range(2)))
    return f,round(best,7),l,c,h


def trial(task):
    f,z,seed=task
    v=replacement(7,f,z,graphics=True,stock_bridge='cpu1',response_seed=seed)
    assert v[1]=='saved' or not v[6]
    return (f,seed,round(swr(z),5),*v)


if __name__=='__main__':
    dest=Path(sys.argv[1])
    dest.mkdir(parents=True,exist_ok=True)
    loads={f:z for _,_,_,f,z in points() if f in EDGES+CONTROLS}
    with ProcessPoolExecutor(6) as pool:
        with (dest/'oracle.csv').open('w',newline='') as dst:
            w=csv.writer(dst,lineterminator='\n')
            w.writerow(['khz','minimum','L','C','side'])
            w.writerows(pool.map(optimum,[(f,loads[f]) for f in EDGES]))
        if '--oracle-only' not in sys.argv:
            with (dest/'edge.csv').open('w',newline='') as dst:
                w=csv.writer(dst,lineterminator='\n')
                w.writerow(['khz','seed','bare',*FIELDS[7:]])
                w.writerows(pool.map(trial,[(f,z,s) for f,z in loads.items() for s in (1,2,3)]))

"""Randomized cold recovery from altered 2K virtual EEPROMs. No serial connection."""
from early_menus import package, request
from concurrent.futures import ProcessPoolExecutor
from rx28 import configured
from pathlib import Path
import subprocess, sys, random, json


def run(task):
    i, seed = task
    rng = random.Random(seed*100+i)
    folder, adapter, source, dest = map(Path, sys.argv[1:5])
    b = json.loads((source/f'{i}-before.json').read_text())['reply']
    assert b["ok"] and not b.get('locked')
    job = package(folder,i)
    rig = configured(job)
    page = "SET ANTENNA vs. INPUT 1"
    grid = b["scopes"]["1"][page]
    count = len(grid)//3
    assert count == (11 if i==44 else 10)
    base = 0x8100 if i==44 else 0x8001
    changes = {}
    for side in range(2):
        for band in rng.sample(range(count),2):
            addr = base+2*(side*count+band)
            assert rig.m.ee[addr] == 0x21
            value = rng.choice((0x24,0x25,0x26,0x41,0x51,0x61))
            changes[addr] = value
    changes[0x80dc] = 1
    for addr, value in changes.items():
        rig.m.ee[addr] = value
    results = {}
    with subprocess.Popen([adapter.resolve()],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                          text=True,encoding="utf8") as child:
        try:
            with rig.cores():
                rig.advance(4500)
                results['restore'] = request(rig,child,'restoreAll',backup=b)
                targets = {addr:rig.m.ee[addr] for addr in changes}
            cold = configured(job)
            cold.m.ee[:] = bytes(rig.m.ee)
            with cold.cores():
                cold.advance(4500)
                results['read'] = request(cold,child,'readAll',cached=True)
        finally:
            child.kill()
    dest.mkdir(exist_ok=True,parents=True)
    (dest/f'{i}-{seed}.json').write_text(json.dumps(dict(results,changes=changes,targets=targets),indent=1))
    after = results['read']['reply']
    same = after['ok'] and all(after[k]==b[k] for k in ('model','firmware','cat','scopes','active','hardware'))
    print(i,seed,results['restore']['reply'].get('error'),same,targets,flush=True)
    assert same and results['restore']['reply']['ok'] and not results['read']['writes']
    assert all(value==(2 if addr==0x80dc else 0x21) for addr,value in targets.items())


if __name__ == '__main__':
    if not __debug__ or len(sys.argv) != 5:
        raise SystemExit('Run with assertions enabled: early_random.py LIBRARY ADAPTER SERVER_RESULTS OUTPUT')
    Path(sys.argv[4]).mkdir(parents=True, exist_ok=False)
    with ProcessPoolExecutor(7) as pool:
        list(pool.map(run,[(i,seed) for seed in (1,2) for i in range(38,45)]))

"""Distinguish TMR2 sampling from FIFO payload use on virtual CPU2."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import argparse
import os

from unicorn import UC_HOOK_MEM_READ
from continuous import IO, PC, BASE
from checkpoint import Checkpoint
from fw import dis
from struct import unpack
from fidelity_run import ROOT, resolve, save
from flash import stock_catalog, load
from rx28 import configured
from timed_io import TimedIO


def run(job):
    i, name, path = job
    r = configured((i, name, *load(path)), cat=False, tuner=True)
    p = r.p
    r.m.adc[5] = p.adc[0] = p.adc[8] = 75
    with r.cores(False):
        r.advance(3000)
    cp = Checkpoint(r)
    code = dis(r.images[1])
    gp = 65536 + int(code[0x102c].split()[-1], 0)
    sites = set()

    def observe(u, op, a, size, value, data):
        sites.add(hex(u.reg_read(PC)-BASE))
    p.u.hook_add(UC_HOOK_MEM_READ, observe, begin=IO+0x810, end=IO+0x813)
    rows = []
    for timer, fifo in ((25, 75), (75, 25), (0, 25)):
        cp.restore()
        sites.clear()
        samples = ""
        address = ""
        b = TimedIO(p, r.time)
        start = p.irqs[21]
        with r.cores(False):
            for j in range(140):
                for k in range(3):
                    b.edge(k != 1, (100, 100 + 10*fifo, 1100)[k])
                    if b.capture.enabled and b.capture.edges:
                        p.c.put(IO+0x810, (100, 100 + 10*timer, 1100)[k] if timer else 0)
                    r.step()
                if j == 0 and sites:
                    pc = int(next(iter(sites)), 16)
                    ins = code[pc + 0x38]
                    assert ins.startswith("addiu $a0, $gp,"), (name, ins)
                    addr = gp + int(ins.split()[-1], 0)
                    address = hex(addr)
                    samples = " ".join(map(str, unpack("<3H", p.u.mem_read(addr, 6))))
                r.advance(r.time + 8)
        tags = [v & 65535 for _, t, _, v, *_ in r.trace if v >> 26 == 4 and t > 3000]
        rows.append([i, name, timer, fifo, p.c.get(IO+0x820), p.c.get(IO+0xa20),
                     hex(p.c.get(IO+0x3200)), p.irqs[21]-start, b.reads,
                     ' '.join(sorted(sites)), address, samples, len(tags), ' '.join(map(str, sorted(set(tags))))])
    print(i, [row[-1] for row in rows], flush=True)
    return rows


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('out', type=Path)
    ap.add_argument('--library', type=Path, action='append', default=[])
    ap.add_argument('--workers', type=int, default=4)
    args = ap.parse_args()
    os.environ['SPE_FAST'] = 'native'
    jobs = [(r['id'], r['name'], resolve(r, [ROOT/'firmware', *args.library]))
            for r in stock_catalog()]
    with ProcessPoolExecutor(args.workers) as pool:
        rows = [row for result in pool.map(run, jobs) for row in result]
    save(args.out, 'id name timer_percent fifo_percent pr2 pr3 oc2con irq reads '
         'tmr2_sites address samples type04_count type04_values', rows)

"""Reboot a keyed stock CPU1. Observe port D instructions and CPU2 inhibition."""
from argparse import ArgumentParser
from concurrent.futures import ProcessPoolExecutor
import os
from pathlib import Path

from unicorn import UC_HOOK_MEM_WRITE
from continuous import BASE, IO, PC
from fidelity_run import ROOT, resolve, save
from flash import load, stock_catalog
from reset_pads import Pads
from rf_gate import keyed, state


def trial(job):
    row, path = job
    i, name = row['id'], row['name']
    images = load(path)
    r = keyed((i, name, *images))
    rf1, kin, kout = state(r, name.endswith('pk1'))[:3]
    assert kin and kout
    def inhibit():
        return (r.p.lines.get(1, 0) >> 14) & 3

    initial = inhibit()
    origin = r.time
    r.hold_reset(0, True)
    first = None
    for _ in range(200):
        r.step()
        if first is None and inhibit() == 3:
            first = round(r.time-origin, 3)
    held = inhibit()
    r.hold_reset(0, False)
    start = r.time
    pad = Pads(0xffff)
    sequence = []

    def trace(u, op, addr, size, value, data):
        if sequence and sequence[-1][-1] in ('L','H'):
            return
        pc = u.reg_read(PC)-BASE
        off = addr-IO-0x860c0
        if off % 16 and not value & 64:
            return
        assert size == 4
        pad.write(off, value, 64, pc)
        sequence.append([i, len(sequence), round(r.time-start,3), hex(pc),
                         hex(int.from_bytes(images[0][pc:pc+4],'little')),
                         hex(off), hex(value & 65535), int(bool(pad.tris&64)),
                         int(bool(pad.latch&64)) if pad.known&64 else 'X', pad.level(64)])

    hook = r.m.u.hook_add(UC_HOOK_MEM_WRITE, trace, begin=IO+0x860c0, end=IO+0x860ff)
    with r.cores(False):
        for _ in range(2000):
            r.step()
            if first is None and inhibit() == 3:
                first = round(r.time-origin, 3)
    r.m.u.hook_del(hook)
    assert sequence and sequence[-1][-1] in ('L','H'), (name,sequence)
    return [i,name,rf1,initial,held,first,inhibit(),sequence[-1][2],sequence[-1][3],
            ''.join(x[-1] for x in sequence)], sequence


if __name__ == '__main__':
    ap = ArgumentParser(description=__doc__)
    ap.add_argument('out',type=Path)
    ap.add_argument('--library',type=Path,required=True)
    ap.add_argument('--workers',type=int,default=5)
    args = ap.parse_args()
    if not __debug__: ap.error('Assertions required')
    os.environ['SPE_FAST']='native'
    jobs = [(r,resolve(r,[ROOT/'firmware',args.library])) for r in stock_catalog()]
    with ProcessPoolExecutor(args.workers) as pool:
        runs, traces = zip(*pool.map(trial,jobs))
    save(args.out/'peer.csv','id build rf1 initial held first_both_ms final driven_ms pc levels',runs)
    save(args.out/'rd6.csv','id order ms pc instruction port_offset value tris latch level',
         (r for trace in traces for r in trace))

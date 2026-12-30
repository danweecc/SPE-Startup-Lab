"""CPU1-only reset, CPU2 and off-chip expanders powered, continued PTT."""
import argparse
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from continuous import BASE, IO, PC
from fidelity_run import ROOT, resolve, save
from flash import load, stock_catalog
from reset_pads import Pads
from rf_gate import keyed, state
from unicorn import UC_HOOK_MEM_WRITE


def run(task):
    row, path = task
    i, name = row['id'], row['name']
    r = keyed((i, name, *load(path)))
    rf1, kin, kout = state(r, name.endswith('pk1'))[:3]
    bus = r.m.i2c
    before = bus.word(33)
    assert not bus.chips[33].reg[0] & 128
    r.hold_reset(0, True)
    r.advance(r.time+20)
    assert bus is r.m.i2c and before == bus.word(33)
    pad = Pads(0xffff)
    change = {}

    def trace(u, op, addr, size, value, data):
        pad.write(addr-IO-0x860c0, value, 64, u.reg_read(PC)-BASE)
        level = pad.level(64)
        if level != 'Z' and level not in change:
            change[level] = (round(r.time-start, 3),hex(u.reg_read(PC)-BASE))

    start = r.time
    r.hold_reset(0, False)
    h = r.m.u.hook_add(UC_HOOK_MEM_WRITE,trace,begin=IO+0x860c0,end=IO+0x860ff)
    released = floating = None
    with r.cores(False):
        for _ in range(2000):
            r.step()
            if floating is None and bus.chips[33].reg[0] & 128:
                floating = round(r.time-start,3)
            if released is None and not bus.word(33) & 128:
                released = round(r.time-start,3)
    r.m.u.hook_del(h)
    return [i,name,rf1,kin,kout,hex(before),*change.get('L',('','')),
            *change.get('H',('','')),released,floating,hex(bus.word(33))]


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('out',type=Path)
    ap.add_argument('--library',type=Path,required=True)
    ap.add_argument('--workers',type=int,default=4)
    if not __debug__: ap.error('Assertions required')
    args = ap.parse_args()
    os.environ['SPE_FAST'] = 'native'
    jobs = [(r,resolve(r,[ROOT/'firmware',args.library])) for r in stock_catalog()]
    with ProcessPoolExecutor(args.workers) as pool:
        save(args.out,'id build rf1 kin kout held_word low_ms low_pc high_ms high_pc kout_low_ms kout_input_ms end_word',
             pool.map(run,jobs))

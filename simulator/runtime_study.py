"""Opt-in timed Rig trials and isolated guest stores to virtual controller registers."""
import argparse
import os
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path

from continuous import IO
from fidelity_run import ROOT, resolve, save
from flash import stock_catalog, load
from rx28 import configured


def guest(chip, stores):
    """Execute a temporary MIPS store sequence in an isolated emulator page."""
    from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_HOOK_MEM_WRITE

    u = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32)
    page = 0x100000
    u.mem_map(page, 4096)
    u.mem_map(IO, 65536)

    def bus(cpu, op, addr, size, value, data):
        chip.io(chip.u, op, addr, size, value, None)
        chip.c.put(addr, value)

    u.hook_add(UC_HOOK_MEM_WRITE, bus, begin=IO, end=IO + 65535)
    code = []
    for reg, value in stores:
        addr = IO + reg
        code.extend([0x3c080000 | (addr >> 16), 0x35080000 | (addr & 65535),
                     0x3c090000 | (value >> 16), 0x35290000 | (value & 65535),
                     0xad090000])
    u.mem_write(page, b''.join(x.to_bytes(4, 'little') for x in code))
    u.emu_start(page, page + 4 * len(code))


def job(side, r, timing):
    chip = (r.m, r.p)[side]
    addr = chip.controller.addr
    word = b'LAB!'
    unlock = [(0xf410, 0xaa996655), (0xf410, 0x556699aa), (0xf408, 0x8000)]
    guest(chip, [(0xf420, addr), (0xf430, int.from_bytes(word, 'little')),
                 (0xf400, 0x4001), *unlock])
    assert chip.controller.pending and bytes(chip.u.mem_read(addr, 4)) == b'\xff'*4
    r.advance(r.time + 1)
    assert bytes(chip.u.mem_read(addr, 4)) == word
    guest(chip, [(0xf400, 0x4004), *unlock, (8, 0x8000)])
    assert chip.controller.pending and chip.controller.on
    # WDTPS=1, nominal 2 ms. Clear at 1 ms. Erase would finish after 5 ms.
    r.advance(r.time + 1)
    guest(chip, [(8, 1)])
    r.advance(r.time + 1)
    assert not timing.resets[side]
    r.advance(r.time + 1)
    new = (r.m, r.p)[side]
    assert timing.resets[side] == 1 and new.c.get(IO + 0xf600) & 16
    assert bytes(new.u.mem_read(addr, 4)) == word
    guest(new, [(0xf420, addr), (0xf400, 0x4004), *unlock])
    r.advance(r.time + 5)
    assert bytes(new.u.mem_read(addr, 4)) == b'\xff'*4


def run(task):
    i, name, path = task
    images = load(path)
    results = []
    for timed in (False, True):
        r = configured((i, name, *images), cat=False, tuner=True)
        m, p = r.m, r.p
        m.adc[5] = p.adc[0] = p.adc[8] = 75
        if timed:
            timing = r.enable_timing(config=(1 << 16, 1 << 16))
        with r.cores(False):
            r.advance(3000)
            if 'CAT NONE' in ' '.join(m.screen()):
                r.advance(9000)
            standby = int('Standby' in ' '.join(m.screen()))
            r.command(128)
            r.advance(r.time + 700)
        results.append([standby, len(m.tx[1]), sha256(m.tx[1]).hexdigest(),
                        sha256(m.ee).hexdigest(), len(m.changes)])
    a, b = results
    counts = [m.bench_io.nacks, m.bench_io.lost, m.bench_io.rejected]
    for side in (0, 1):
        job(side, r, timing)
    row = [i, name, a[0], b[0], a[1], b[1], int(a[2] == b[2]), int(a[3] == b[3]),
           a[4], b[4], *counts, *timing.resets]
    print(row, flush=True)
    return row


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('out', type=Path)
    ap.add_argument('--library', type=Path, action='append', default=[])
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--ids', type=int, nargs='+')
    args = ap.parse_args()
    if not __debug__:
        ap.error('Enable assertions')
    os.environ['SPE_FAST'] = 'native'
    jobs = [(r['id'], r['name'], resolve(r, [ROOT/'firmware', *args.library]))
            for r in stock_catalog() if not args.ids or r['id'] in args.ids]
    with ProcessPoolExecutor(args.workers) as pool:
        rows = list(pool.map(run, jobs))
    save(args.out, 'id name baseline_standby timed_standby baseline_bytes timed_bytes '
         'same_reply same_eeprom baseline_writes timed_writes nacks lost rejected wdt1 wdt2', rows)

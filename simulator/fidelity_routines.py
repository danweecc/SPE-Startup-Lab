"""Replay bounded stock routines on disposable Lab devices. No hardware targets."""
import argparse
import csv
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from struct import unpack_from

from unicorn.mips_const import UC_MIPS_REG_0, UC_MIPS_REG_SP, UC_MIPS_REG_RA
from continuous import BASE, IO, PC
from fidelity_run import ROOT, Recorder, resolve, save
from flash import load, stock_catalog
from rx28 import configured

BASELINE = ROOT/'hardware/fidelity/unseen.csv'


def gaps():
    with BASELINE.open() as f:
        return list(csv.DictReader(f))


def run(job):
    row, path = job
    i = row['id']
    images = load(path)
    rig = configured((i, row['name'], *images))
    runtime = rig.enable_timing(channel=0, software_reset=True)
    original = bytes(rig.m.ee)
    result = []
    for side, chip in enumerate((rig.m, rig.p)):
        cpu = side + 1
        sites = {int(x['offset'], 16): int(x['sites'].split()[0], 16)
                 for x in gaps() if int(x['id']) == i and int(x['cpu']) == cpu}
        h = Recorder(chip)
        u = chip.u

        def word(pc):
            return unpack_from('<I', images[side], pc)[0]

        def execute(phase, start, stop):
            h.phase = phase
            chip.budget = chip.slice_limit = 1024
            u.emu_start(BASE + start, BASE + stop, count=1024)
            if u.reg_read(PC) not in (BASE+stop, BASE+stop-4):
                raise RuntimeError((i, cpu, phase, hex(u.reg_read(PC)), hex(stop)))

        # Supply one synthetic outgoing byte to the stock load/store tail.
        for channel, offset in enumerate((0x6020, 0x6220)):
            if offset not in sites:
                continue
            pc = sites[offset]
            load_byte = word(pc-12)
            assert load_byte >> 26 == 36 and not load_byte & 65535
            u.reg_write(UC_MIPS_REG_0 + ((load_byte >> 21) & 31), 0x80000100)
            u.mem_write(0x100, b'Z')
            execute('tx-tail', pc-12, pc+4)
            chip.bench_io.advance(2)
            assert list(chip.tx[channel]) == [90]

        if 0x5060 in sites:
            # Execute the entire I2C receive helper through its return slot.
            pc = sites[0x5060]
            chip.c.put(IO+0x5010, 0x40)
            u.reg_write(UC_MIPS_REG_RA, BASE+0x1000)
            execute('receive', pc-52, 0x1000)
            assert not chip.c.get(IO+0x5010) & 64

        # Call the guest word writer with a scratch destination only.
        ctl = chip.controller
        target = ctl.addr
        u.reg_write(UC_MIPS_REG_SP, 0x80007000)
        u.reg_write(UC_MIPS_REG_RA, BASE+0x1000)
        u.reg_write(UC_MIPS_REG_0+4, target)
        u.reg_write(UC_MIPS_REG_0+5, 0x12345678)
        pc = sites[0xf420]
        poll = sites[0xf408]+4
        execute('program', pc-32, poll)
        assert ctl.pending and ctl.pending[1] == target
        assert bytes(u.mem_read(target,4)) == b'\xff'*4
        ctl.advance(rig.time + runtime.word_ms)
        execute('complete', poll, 0x1000)
        assert not ctl.control & 0xe000
        assert bytes(u.mem_read(target,4)) == b'\x78\x56\x34\x12'

        # Reconstruct live-in registers for the final straight-line reset block.
        # Some CPU2 builds keep the RSWRSTSET base across a preceding call.
        pc = sites[0xf610]
        block = list(range(pc-20, pc, 4))
        writes = [q for q in block if word(q) >> 26 == 43]
        assert len(writes) == 4
        for q, value in zip(writes, (0, 0xaa996655, 0x556699aa, 1)):
            instr = word(q)
            assert instr & 65535 == (0xf618 if value == 1 else 0xf230)
            u.reg_write(UC_MIPS_REG_0+((instr >> 21) & 31), 0xbf810000)
            if value:
                u.reg_write(UC_MIPS_REG_0+((instr >> 16) & 31), value)
        # If the read base is loaded inside this block it can reuse the
        # preceding store's source register. Do not clobber its live-in value.
        if not any(word(q) >> 26 == 15 for q in block):
            u.reg_write(UC_MIPS_REG_0+((word(pc) >> 21) & 31), 0xbf810000)
        h.phase = 'reset-tail'
        chip.budget = chip.slice_limit = 64
        u.emu_start(BASE+writes[0], BASE+pc+4, count=16)
        h.close()
        assert ctl.reset_requested, (i, cpu, ctl.system_key, ctl.reset_armed)
        ctl.advance(rig.time)
        new = (rig.m, rig.p)[side]
        assert new is not chip and new.c.get(IO+0xf600) & 64
        assert bytes(new.u.mem_read(target,4)) == b'\x78\x56\x34\x12'
        assert bytes(rig.m.ee) == original
        for key, hits in sorted(h.count.items()):
            phase, offset, size, op = key
            if offset in sites or offset == 0xf618:
                result.append([i,cpu,hex(offset),size,op,phase,hex(h.sites[key]-BASE),hits])
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out', type=Path)
    parser.add_argument('--library', required=True, type=Path)
    parser.add_argument('--workers', type=int, default=4)
    parser.add_argument('--ids', type=int, nargs='+')
    args = parser.parse_args()
    if not __debug__:
        parser.error('Assertions required')
    os.environ['SPE_FAST'] = 'python'
    jobs = [(r, resolve(r, [ROOT/'firmware', args.library]))
            for r in stock_catalog() if not args.ids or r['id'] in args.ids]
    with ProcessPoolExecutor(args.workers) as pool:
        save(args.out, 'id cpu offset size op phase pc hits',
             (s for rows in pool.map(run, jobs) for s in rows))

"""Replay timer loads at the observed event queue sites in stock CPU1."""
import csv
import struct
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from continuous import BASE, PC, UC_MIPS_REG_GP
from core_matrix import jobs
from fw import dis
from rx28 import configured
from unicorn import UC_HOOK_MEM_WRITE


def run(task):
    job, event, call = task
    code = job[2]
    d = dis(code)
    assert d[call] == 'jal 0xd001818'
    store = call - 28
    assert d[store].startswith('sh ') and '($gp)' in d[store]
    r = configured(job,cat=True,tuner=True)
    r.board.schematic = True
    r.io.set(4,True)
    with r.cores(False):
        r.advance(3300)
        r.press(13)
        r.advance(4200)
        r.setptt(1)
        r.m.adc[:5] = [180,8,180,8,100]
        r.advance(4710)
    addr = (r.m.u.reg_read(UC_MIPS_REG_GP)+struct.unpack_from('<h',code,store)[0]) & 65535
    writes = []

    def capture(u, op, a, size, value, data):
        if value and not writes:
            writes.append((r.time-4710,value,hex(u.reg_read(PC)-BASE)))

    r.m.u.hook_add(UC_HOOK_MEM_WRITE,capture,begin=addr,end=addr+1)
    r.board.faults.add('SWR trip' if event==21 else 'Drive trip')
    if event==21:
        r.m.adc[1] = 160
    with r.cores(False):
        r.advance(4910)
    tests = [d[k].split(', ')[-1] for k in range(store-48,store,4) if d[k].startswith('sltiu ')]
    return [job[1],event,hex(call),hex(store),hex(addr),' '.join(tests),*(writes or [(None,None,None)])[0]]


if __name__ == '__main__':
    folder = Path(sys.argv[2])
    with (folder/'trip-delay.csv').open() as f:
        sites = {(r['build'],int(r['event'])):int(r['caller'],16) for r in csv.DictReader(f)
                 if r['stimulus'] != 'ADC only' and r['caller']}
    with ProcessPoolExecutor(5) as pool, (folder/'trip-timers.csv').open('w',newline='') as f:
        w = csv.writer(f,lineterminator='\n')
        w.writerow('build event caller store offset nearby_sltiu start_ms ticks write_pc'.split())
        for row in pool.map(run,[(j,e,sites[j[1],e]) for j in jobs(Path(sys.argv[1])) for e in (21,22)]):
            w.writerow(row)
            f.flush()

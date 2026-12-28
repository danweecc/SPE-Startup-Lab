"""Measure warning event enqueue and RF1 separately, relative to fault assertion."""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from checkpoint import Checkpoint
from continuous import BASE, UC_HOOK_CODE, UC_MIPS_REG_A0, UC_MIPS_REG_RA
from core_matrix import jobs
from rx28 import configured


def run(job):
    r = configured(job, cat=True, tuner=True)
    r.board.schematic = True
    r.io.set(4, True)
    warnings = {}

    def enqueue(u, address, size, data):
        event = u.reg_read(UC_MIPS_REG_A0)
        if event in (21, 22):
            warnings.setdefault(event, (r.time, hex(u.reg_read(UC_MIPS_REG_RA)-BASE-8)))

    r.m.u.hook_add(UC_HOOK_CODE, enqueue, begin=BASE+0x1818, end=BASE+0x1818)
    with r.cores(False):
        r.advance(3300)
        r.press(13)
        r.advance(4200)
        r.setptt(1)
        r.m.adc[:5] = [180,8,180,8,100]
        r.advance(4710)
    snap = Checkpoint(r)
    rows = []
    for fault, rev in [('Drive trip',8),('SWR trip',8),('SWR trip',160),('ADC only',160)]:
        snap.restore()
        warnings.clear()
        start = r.time
        r.m.adc[1] = rev
        if fault != 'ADC only':
            r.board.faults.add(fault)
        inhibit = None
        with r.cores(False):
            for _ in range(3600):
                r.step()
                if inhibit is None and r.m.lines.get(5,0) & 2:
                    inhibit = r.time - start
        event = 22 if fault == 'Drive trip' else 21
        when, pc = warnings.get(event,(None,None))
        rows.append([job[1],fault,rev,event,pc,when-start if when else None,inhibit])
    return rows


if __name__ == '__main__':
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2],'w',newline='') as f:
        w = csv.writer(f,lineterminator='\n')
        w.writerow('build stimulus AN1 event caller queued_ms RF1_ms'.split())
        for rows in pool.map(run,jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()

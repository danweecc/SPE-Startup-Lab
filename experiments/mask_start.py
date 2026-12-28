"""Offline restart with single SPI2 report classes withheld or delivered."""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from continuous import BASE, PC, IO, UC_MIPS_REG_RA
from unicorn import UC_HOOK_MEM_WRITE
from core_matrix import jobs
from rx28 import configured
from checkpoint import Checkpoint


def run(job):
    r = configured(job,cat=True,tuner=True)
    r.board.schematic = True
    r.io.set(4,True)
    with r.cores(False):
        r.advance(3300)
        r.press(13)
        r.advance(4200)
        r.setptt(1)
        r.m.adc[:5] = [180,8,180,8,100]
        r.advance(4700)
    r.reset_cpu(1)
    writes = []
    def capture(u,op,a,size,v,data):
        if v & 0xc000 and (not writes or writes[-1][1] != v>>14 & 3):
            writes.append((r.time-4700,v>>14 & 3,hex(u.reg_read(PC)-BASE),
                           hex(u.reg_read(UC_MIPS_REG_RA)-BASE-8)))
    r.p.u.hook_add(UC_HOOK_MEM_WRITE,capture,begin=IO+0x86050,end=IO+0x86053)
    with r.cores(False):
        r.advance(4710)
        r.setptt(0)
        r.m.adc[:5] = [0]*5
        r.advance(5440)
    save = Checkpoint(r)
    rows = []
    for case in ('all','only23','no23','idle'):
        save.restore()
        writes.clear()
        seen = {}
        with r.cores(False):
            while r.time < 5500:
                r.step()
                if r.p.spi:
                    w = r.p.spi[0]
                    if w:
                        t = w >> 26
                        if case=='idle' or (case=='only23' and t!=35) or (case=='no23' and t==35):
                            r.p.spi[0] = 0
                        else:
                            seen.setdefault(t,r.time-4700)
        rows.append([job[1],case,seen.get(35),','.join(hex(t) for t in sorted(seen)),
                     ' '.join(f'{ms}/{mask}/{pc}/{call}' for ms,mask,pc,call in writes),
                     r.p.lines.get(1,0)>>14 & 3,int(bool(r.p.lines.get(5,0)&1)==job[1].endswith('pk1'))])
    # Separate CPU1 reset trial after idle SPI, between native contexts.
    old = r.m
    assert any(old.lcd)
    r.hold_reset(0, True)
    assert r.m is not old and r.m.i2c is old.i2c and r.m.pots is old.pots
    with r.cores(False):
        r.advance(5510)
    assert r.m.lcd == old.lcd and r.m.led == old.led and r.m.pointer == old.pointer
    r.hold_reset(0, False)
    return rows


if __name__ == '__main__':
    with ProcessPoolExecutor(5) as pool,open(sys.argv[2],'w',newline='') as f:
        w = csv.writer(f,lineterminator='\n')
        w.writerow('build pass first23 tags changes_ms_mask_writer_caller mask800 supply800'.split())
        for rows in pool.map(run,jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()

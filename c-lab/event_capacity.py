"""Isolate stock event FIFO functions in disposable CPU memory. No device I/O."""
import csv
import sys
from pathlib import Path
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32
from unicorn.mips_const import UC_MIPS_REG_GP, UC_MIPS_REG_RA, UC_MIPS_REG_A0, UC_MIPS_REG_V0
from stock_pickup import OUT, jobs
from rx28 import configured


def check(image):
    u=Uc(UC_ARCH_MIPS,UC_MODE_MIPS32)
    u.mem_map(0,0x10000)
    u.mem_map(0x1d001000,4096)
    u.mem_write(0x1d001818,image[0x1818:0x18cc])
    u.reg_write(UC_MIPS_REG_GP,0x80008170)
    def call(offset,x=0):
        u.reg_write(UC_MIPS_REG_RA,0x9d001f00)
        u.reg_write(UC_MIPS_REG_A0,x)
        u.emu_start(0x9d000000+offset,0x9d001f00,count=64)
        return u.reg_read(UC_MIPS_REG_V0)
    for n in (1,62,63,64,65,129):
        events=[3]+[0x2000+i for i in range(1,n)]
        replies=[call(0x1818,x) for x in events]
        got=[call(0x1884) for _ in range(min(n,63))]
        assert got==events[-63:] and call(0x1884)==0,(n,got[:4])
        yield [n,len(got),int(3 in got),got[0],got[-1],min(replies),max(replies)]
    for sentinel in (1,3,21,22,0x10a,255,65535):
        call(0x1818,sentinel)
        for i in range(63):call(0x1818,0x4000+i)
        assert [call(0x1884) for i in range(63)]==list(range(0x4000,0x403f))

if __name__=='__main__':
    with (OUT/'event-capacity.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('build cpu count retained event3 first last min_result max_result'.split())
        for job in jobs(Path(sys.argv[1])):
            r=configured(job,cat=False,tuner=True)
            for cpu,image in enumerate(r.images,1):
                for data in check(image):w.writerow([job[1],cpu,*data])

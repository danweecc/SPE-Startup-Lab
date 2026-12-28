"""Replay an isolated original 61-word loop, then test overlap propagation on OFF."""
from concurrent.futures import ProcessPoolExecutor
import sys,csv
from unicorn import Uc,UC_ARCH_MIPS,UC_MODE_MIPS32,UC_HOOK_MEM_WRITE
from unicorn.mips_const import UC_MIPS_REG_A1,UC_MIPS_REG_V0
from pathlib import Path
from fw import dis
from stock_bounds import H,TABLE,configured,jobs,BASE


def run(job):
    i,name,b,_=job
    table=TABLE[name]
    if not table['ram1']:
        return [i,name]+['']*9
    d=dis(b)
    k,=[k for k,v in d.items() if v.startswith('addiu $a2, $v0, 0x1')
        and d.get(k+24,'').endswith('0x3d') and d.get(k+32,'').startswith('sw ')]
    start=int(d[k].split()[-1],0)
    cpu=Uc(UC_ARCH_MIPS,UC_MODE_MIPS32)
    cpu.mem_map(0,65536)
    cpu.mem_map(BASE&0x1fffffff,0x80000)
    cpu.mem_write(BASE&0x1fffffff,bytes(b))
    cpu.reg_write(UC_MIPS_REG_V0,0xa0000000)
    cpu.reg_write(UC_MIPS_REG_A1,0x1234)
    observed=[]
    cpu.hook_add(UC_HOOK_MEM_WRITE,lambda u,o,a,n,v,_:observed.append((a,n,v)))
    cpu.emu_start(BASE+k,BASE+k+36,count=800)
    assert observed==[(start+j*4,4,0x1234) for j in range(61)],(i,observed[:3])
    ram2=int(table['ram2'],0)
    limit=ram2+int(table['off_bytes'])//2
    size=max(0,limit-start)
    assert start>=ram2 and size<=244
    result=[i,name,hex(k),hex(start),hex(start+243),hex(ram2),hex(limit-1),start-limit]
    if not size:return result+['','','']
    # Counterfactual: transfer ONLY overlapping bytes. No claim that ordinary
    # standby or OFF reaches the sample initializer.
    r=configured(job,True,True)
    m=r.m
    r.p.port[6]=r.p.port.get(6,0)|32768
    tags=bytes(1+(j+13)%49 for j in range(72))
    m.ee[0x8200:0x8248]=tags
    r.advance(2200)
    ee=int(table['input2_ee'],0)+start-ram2
    orig=bytes(m.u.mem_read(start,size))
    payload=bytes(cpu.mem_read(start,size))
    assert orig==bytes(m.ee[ee:ee+size]),(i,orig,ee)
    m.u.mem_write(start,payload)
    r.press(10)
    r.advance(r.time+2200)
    actual=bytes(m.ee[ee:ee+size])
    return result+[hex(ee),orig.hex(),actual.hex()]


if __name__=='__main__':
    with ProcessPoolExecutor(4) as pool,open(H/'bounds-study/sample.csv','w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id build loop sample_first sample_last ram2 ram2_last gap_bytes affected_ee before after_off'.split())
        for row in pool.map(run,jobs(Path(sys.argv[1]))):
            w.writerow(row)
            f.flush()

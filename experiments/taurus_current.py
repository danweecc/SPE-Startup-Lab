"""Execute the two original Taurus mismatch qualifiers without peripheral access."""
from current_trim import ROOT, jobs, fields, dis, BASE, off, csv, Uc, UC_ARCH_MIPS, UC_MODE_MIPS32
from unicorn.mips_const import UC_MIPS_REG_GP, UC_MIPS_REG_SP, UC_MIPS_REG_RA, UC_MIPS_REG_PC
from hashlib import sha256
from rf_layout import layout


def replay(job):
    _,name,b,_=job
    z=dis(b)
    gp=65536+off(z[0x102c])
    current=fields(z)["I"]
    refs=[k for k,v in z.items() if v.startswith("lhu ") and
          v.endswith(hex(current)+"($gp)") and 0x4000<k<0xf000]
    if not refs:
        return []
    a=refs[0]-28
    h=refs[2]-16
    assert [off(z[k+4]) for k in refs]==[91,51,51]
    swr=off(z[a])
    assert gp+swr==layout(sha256(b).hexdigest())["antenna_swr"]==gp+off(z[h])
    cpu=Uc(UC_ARCH_MIPS,UC_MODE_MIPS32)
    cpu.mem_map(0x1d000000,0x80000)
    cpu.mem_write(0x1d000000,b)
    cpu.mem_map(0,65536)
    cpu.reg_write(UC_MIPS_REG_GP,0xa0000000+gp)
    def put(addr,val):
        cpu.mem_write(gp+addr,val.to_bytes(2,"little"))
    rows=[]
    for fn,threshold,limit,flag in [(a,91,161,-0x7dd8),(h,51,500,-0x7dd9)]:
        for reading in (threshold-1,threshold):
            for ratio in (limit-1,limit):
                cpu.mem_write(0,bytes(65536))
                put(swr,ratio)
                put(current,reading)
                put(-0x7fde,100)
                put(-0x7daa,1)
                flags=[]
                for _ in range(3):
                    cpu.reg_write(UC_MIPS_REG_SP,0xa000e000)
                    cpu.reg_write(UC_MIPS_REG_RA,BASE+0x60000)
                    cpu.emu_start(BASE+fn,BASE+0x60000,count=120)
                    assert cpu.reg_read(UC_MIPS_REG_PC)==BASE+0x60000
                    flags.append(cpu.mem_read(gp+flag,1)[0])
                assert flags==[0,0,int(ratio==limit and reading==threshold)],(name,fn,reading,ratio,flags)
                rows.append(dict(build=name,entry=hex(fn),raw_dA=reading,swr_x100=ratio,
                                 reference_x100=100,flag=hex(gp+flag),samples="".join(map(str,flags))))
    return rows


if __name__=="__main__":
    rows=[row for job in jobs(ROOT/"firmware") if job[1].endswith((".pk4",".pk5")) for row in replay(job)]
    assert len(rows)==24
    with (ROOT/"evidence/taurus-current.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,rows[0])
        w.writeheader()
        w.writerows(rows)

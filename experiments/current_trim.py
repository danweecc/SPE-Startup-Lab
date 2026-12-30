"""Execute original meter and status arithmetic in isolated, volatile RAM."""
import csv
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'simulator'))
from core_matrix import jobs
from rails_replay import BASE, off, fields, dis
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32
from unicorn.mips_const import (UC_MIPS_REG_GP, UC_MIPS_REG_SP, UC_MIPS_REG_A0,
                               UC_MIPS_REG_PC, UC_MIPS_REG_S0, UC_MIPS_REG_LO)


def trace(job):
    i,name,b,_=job
    z=dis(b)
    reg=fields(z)
    gp=65536+off(z[0x102c])
    lcd,=[k for k,v in z.items() if v.startswith('lbu ') and
          z.get(k+4,'').startswith('seh ') and z.get(k+24,'').startswith('lb ')
          and any(z.get(j,'')=='sh $zero, 6($s0)' for j in range(k+88,k+164,4))]
    gain=off(z[lcd])
    bias=off(z[lcd+24])
    stop=next(j for j in range(lcd,lcd+172,4) if z[j].startswith('jal '))
    status=[k for k,v in z.items() if v.startswith('lhu ') and
            v.endswith(hex(reg['I'])+'($gp)') and z[k+4].startswith('lbu ') and
            off(z[k+4])==gain and z[k+8].endswith(', 0x64') and
            z[k+40].startswith('divu ')]
    assert len(status)==(0 if i==24 else 1),(i,status)
    cpu=Uc(UC_ARCH_MIPS,UC_MODE_MIPS32)
    cpu.mem_map(0x1d000000,0x80000)
    cpu.mem_write(0x1d000000,b)
    cpu.mem_map(0,65536)
    cpu.reg_write(UC_MIPS_REG_GP,0xa0000000+gp)
    from unicorn import UC_HOOK_CODE
    for end in [stop]+[x+40 for x in status]:
        cpu.hook_add(UC_HOOK_CODE,lambda c,*args:c.emu_stop(),begin=BASE+end,end=BASE+end)
    def run(a,end):
        cpu.reg_write(UC_MIPS_REG_SP,0xa000e000)
        cpu.emu_start(BASE+a,BASE+0x70000,count=70)
        assert cpu.reg_read(UC_MIPS_REG_PC)==BASE+end,(name,hex(a),hex(end),hex(cpu.reg_read(UC_MIPS_REG_PC)),raw,pct)
    results=[]
    for pct,offset in [(50,-99),(69,-1),(100,0),(108,1),(150,99)]:
        cpu.mem_write(gp+gain,bytes([pct]))
        cpu.mem_write(gp+bias,bytes([offset&255]))
        for raw in [0,1,2,3,4,5,10,119,120,121,242,444,825]:
            cpu.reg_write(UC_MIPS_REG_A0,raw)
            run(lcd,stop)
            addr=cpu.reg_read(UC_MIPS_REG_S0)&65535
            meter=int.from_bytes(cpu.mem_read(addr+6,2),'little')
            scaled=raw*pct//100
            if status:
                cpu.mem_write(gp+reg['I'],raw.to_bytes(2,'little'))
                run(status[0],status[0]+40)
                assert cpu.reg_read(UC_MIPS_REG_LO)==scaled,name
            results.append((scaled+offset,meter))
    floor,=[t for t in (0,3) if all((v if v>=t else 0)==m for v,m in results)]
    cell=0x809b if name.endswith('pk1') else 0x80a1
    return dict(build=name,offset_cell=hex(cell),gain_cell=hex(cell+1),
                offset_ram=hex(gp+bias),gain_ram=hex(gp+gain),raw_ram=hex(gp+reg["I"]),
                lcd=hex(lcd),lcd_min_dA=floor,status=hex(status[0]) if status else "",
                cases=len(results))


if __name__=="__main__":
    rows=[trace(j) for j in jobs(ROOT/"firmware")]
    assert len(rows)==37
    with (ROOT/"evidence/current-trim.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,rows[0])
        w.writeheader()
        w.writerows(rows)

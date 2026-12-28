"""Trace CPU2 IC5 sample buffer ownership in original paired applications."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import csv,sys
from collections import Counter
from unicorn import UC_HOOK_MEM_WRITE,UC_HOOK_MEM_READ,UC_MEM_WRITE
from unicorn.mips_const import UC_MIPS_REG_PC
from core_matrix import jobs
from rx28 import configured
from fw import dis
from lab import IO

H=Path(__file__).resolve().parents[1]/'hardware'
with (H/'duty.csv').open() as f:
    count_addr={r['build']:r['peer_count_address'] for r in csv.DictReader(f)}


def run(job):
    i,name=job[:2]
    r=configured(job,cat=True,tuner=True)
    p=r.p
    with r.cores(False):
        r.m.adc[5]=p.adc[0]=p.adc[8]=75
        r.advance(3000)
    cell=count_addr[name]
    accesses=Counter()
    refs=[]
    if cell:
        addr=int(cell,0)
        z=dis(job[3])
        gp=65536+int(z[0x102c].split()[-1],0)
        suffix=f', {addr-gp:#x}($gp)'
        refs=[hex(k) for k,s in z.items() if s.endswith(suffix)]
        def hook(u,op,a,n,v,_):
            kind='read' if op!=UC_MEM_WRITE else 'reset' if a==addr and not v else 'write'
            accesses[kind,hex(u.reg_read(UC_MIPS_REG_PC)-0x9d000000),a-addr]+=1
        p.u.hook_add(UC_HOOK_MEM_WRITE|UC_HOOK_MEM_READ,hook,begin=addr-8,end=addr+1)
        p.u.ctl_flush_tb()
    rows=[]
    with r.cores(False):
        for duty in (25,75):
            accesses.clear()
            before=p.irqs[21]
            start=r.time
            for j in range(60):
                for k,t in enumerate((100,100+duty*10,1100)):
                    p.port[3]=(p.port.get(3,0)&~4096)|(4096 if k!=1 else 0)
                    p.c.put(IO+0x810,t)
                    p.flag(0x81030,1<<21)
                    r.step()
                r.advance(r.time+8)
            reports=[v&65535 for _,t,_,v,*_ in r.trace if t>start and v>>26==4]
            def total(kind,buffer):
                return sum(n for (act,pc,offset),n in accesses.items() if act==kind and (offset<0)==buffer)
            rows.append([i,name,duty,cell,' '.join(refs),p.irqs[21]-before,total('write',True),
                         total('read',True),total('reset',False),
                         ' '.join(sorted({pc for (act,pc,o) in accesses if act=='read' and o<0})),
                         ' '.join(map(str,reports))])
    return rows


if __name__=='__main__':
    with ProcessPoolExecutor(4) as pool,open(H/'bounds-study/ic5.csv','w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id build duty count_ram count_gp_sites irqs sample_writes sample_reads counter_resets sample_read_pc spi04'.split())
        for data in pool.map(run,jobs(Path(sys.argv[1]))):
            w.writerows(data)
            f.flush()

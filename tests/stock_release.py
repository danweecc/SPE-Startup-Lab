"""Stock timer trace. PTT without RF, first in standby then in operate."""
from spi_compare import configured,Pair,Path,sys,catalog,csv,ProcessPoolExecutor
from unicorn import UC_HOOK_CODE
from unicorn.mips_const import UC_MIPS_REG_A0,UC_MIPS_REG_RA,UC_MIPS_REG_GP
from lab import BASE
from capstone import Cs, CS_ARCH_MIPS, CS_MODE_MIPS32
import struct
root=Path(__file__).resolve().parents[1]

def run(task):
    x,lib=task
    name=x['name']
    a,b=Pair().install(next(Path(lib).rglob(name)).read_bytes())
    site=next((int(row['call'],16) for row in csv.DictReader((root/'hardware/rf-study/queue2.csv').open()) if row['build']==name and row['tags']=='0x30'),0)
    center=site or (0x2dd0 if x['id'] in (12,32) else 0x2e80)
    rows=[]
    for mode in ('standby','operate'):
        r=configured((x['id'],name,a,b),tuner=True)
        m,p=r.m,r.p
        m.adc[5]=p.adc[0]=p.adc[8]=75
        p.adc[1:3]=[500,512 if name.endswith(('pk4','pk5')) else 0]
        q=[]
        def enqueue(u,pc,size,d):
            if u.reg_read(UC_MIPS_REG_A0)&0xffffffff==0xc0000000:
                q.append((r.time-start,hex((u.reg_read(UC_MIPS_REG_RA)-BASE-8)&0xffffffff)))
        start=0
        m.u.hook_add(UC_HOOK_CODE,enqueue,begin=BASE+0x1970,end=BASE+0x1970)
        seen=set()
        def branch(u,pc,size,d):
            seen.add(pc-BASE)
        m.u.hook_add(UC_HOOK_CODE,branch,begin=BASE+center-448,end=BASE+center+12)
        r.advance(2800)
        if "CAT NONE" in " ".join(m.screen()):r.advance(9000)
        if mode=="operate":r.press(13)
        r.advance(r.time+800)
        seen.clear()
        for v in [0,1,3,2,0]:
            start=r.time
            q.clear()
            r.trace.clear()
            r.setptt(v)
            r.advance(start+120)
            ops=[t[2] for t in r.trace if t[2]>>26==35]
            tx=[t[1]-start for t in r.trace if t[2]>>26==48]
            rows.append(dict(name=name,mode=mode,ptt=v,site=hex(site),enqueue=' '.join(str(t) for t,k in q),caller=' '.join(k for t,k in q),wire=' '.join(map(str,tx)),state=hex(ops[-1]) if ops else '',mask=p.lines.get(1,0)>>14&3,rf1=m.lines.get(5,0)>>1&1,pcs=' '.join(f'{pc:x}' for pc in sorted(seen))))
            seen.clear()

    return rows
if __name__=='__main__':
    with ProcessPoolExecutor(7) as pool,open(sys.argv[2],'w',newline='') as f:
        for j,rows in enumerate(pool.map(run,[(x,sys.argv[1]) for x in catalog()])):
            if not j:
                w=csv.DictWriter(f,list(rows[0]),lineterminator='\n')
                w.writeheader()
            w.writerows(rows)
            f.flush()

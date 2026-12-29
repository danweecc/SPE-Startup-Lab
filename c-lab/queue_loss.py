"""Drop one consumed stock event in disposable RAM. Compare matched controls."""
from stock_pickup import keyed,state,jobs,OUT,csv,sys,Path,ProcessPoolExecutor,Checkpoint
from unicorn import UC_HOOK_MEM_READ
from unicorn.mips_const import UC_MIPS_REG_PC

def run(job):
    name=job[1]
    large=name.endswith('.pk1')
    r=keyed(job)
    m=r.m
    base=Checkpoint(r)
    q=int.from_bytes(m.u.mem_read(0x1d001840,2),'little')
    def hook(u,op,a,n,v,_):
        if u.reg_read(UC_MIPS_REG_PC)&0xfffff!=0x18c0:return
        val=int.from_bytes(u.mem_read(a,n),'little')
        if val==target:
            seen.append(round(r.time-start,1))
            if drop and len(seen)==1:u.mem_write(a,bytes(n))
    m.u.hook_add(UC_HOOK_MEM_READ,hook,begin=q,end=q+127)
    m.u.ctl_flush_tb()
    rows=[]
    extended=len(sys.argv)>2 and sys.argv[2]=="extended"
    for case,k,target in [('band',0,3),('reflect',0,21),('ANT',4,260),('POWER',11,267),('OP',13,269),('OFF',10,266)]:
        if extended and case!="reflect":continue
        for drop in (0,1):
            base.restore()
            r.delta=18000
            seen=[]
            start=r.time
            if k:
                r.setptt(0)
                r.plant.forward=r.plant.drive=False
                m.adc[:5]=[0]*5
                m.adc[8]=0
                with r.cores(False):r.advance(start+420)
                r.press(k)
            elif case=='band':r.plant.khz=14060
            else:m.adc[1]=m.adc[3]=165
            seen.clear()
            start=r.time
            with r.cores(False):
                for j in range(10000 if extended else 5000 if case=='OFF' else 2400):
                    r.step()
                    if not r.board.live:break
            rows.append([name,case,hex(target),drop,len(seen),seen[0] if seen else '',int(r.board.live),*state(r,large)[:3],state(r,large)[8],state(r,large)[9],m.pots[0],m.led,' '.join(' '.join(m.screen()).replace('~',' ').split())[:120]])
    return rows

if __name__=='__main__':
    extended=len(sys.argv)>2 and sys.argv[2]=='extended'
    with ProcessPoolExecutor(6) as pool,(OUT/('queue-reflect.csv' if extended else 'queue-loss.csv')).open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('build case event drop seen first_ms live RF1 KIN KOUT filter antenna pot LED display'.split())
        for rows in pool.map(run,jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()

"""Observe stock queue traffic and simulated expander faults. No device access."""
from stock_pickup import keyed,state,jobs,OUT,csv,sys,Path,ProcessPoolExecutor,Checkpoint
from unicorn import UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_MEM_READ
from unicorn.mips_const import UC_MIPS_REG_PC,UC_MIPS_REG_RA

def run(job):
    name=job[1]
    large=name.endswith('.pk1')
    r=keyed(job)
    m=r.m
    keyed_base=Checkpoint(r)
    queues=[]
    for cpu in (m,r.p):
        u=cpu.u
        q=int.from_bytes(u.mem_read(0x1d001840,2),'little')
        def hook(u,op,a,n,v,_,cpu=cpu):
            pc=u.reg_read(UC_MIPS_REG_PC)&0xfffff
            if pc==0x1850 or 0x1884<=pc<=0x18c8:
                read=op==UC_MEM_READ
                if read:v=int.from_bytes(u.mem_read(a,n),'little')
                ra=u.reg_read(UC_MIPS_REG_RA)&0xfffff
                events.append((round((r.time-start)*10),1 if cpu is m else 2,'get' if read else 'put',pc,ra,v))
        u.hook_add(UC_HOOK_MEM_READ|UC_HOOK_MEM_WRITE,hook,begin=q,end=q+127)
        u.ctl_flush_tb()
    rows=[]
    for case in ('control','wrong_filter','reflect','idle','ANT','POWER','OP','OFF'):
        keyed_base.restore()
        events=[]
        start=r.time
        r.delta=18000
        if case in ('idle','ANT','POWER','OP','OFF'):
            r.setptt(0)
            r.plant.forward=r.plant.drive=False
            m.adc[:5]=[0]*5
            m.adc[8]=0
            with r.cores(False):r.advance(start+420)
            if case!='idle':r.press({'ANT':4,'POWER':11,'OP':13,'OFF':10}[case])
            events.clear()
            start=r.time
        if case=='reflect':m.adc[1]=m.adc[3]=165
        bus=m.i2c
        addr=33 if large else 34
        dev=bus.chips[addr]
        def filt():return state(r,large)[8]
        original=filt()
        if case=='wrong_filter':
            if large:dev.reg[21]^=4
            else:dev.reg[20],dev.reg[21]=32,0
            assert filt()!=original,(name,original)
        initial=filt()
        reads=[]
        rd=bus.read
        def spy(x):
            if x and x[0]>>1==addr:reads.append(dev.addr())
            return rd(x)
        bus.read=spy
        changed=None
        with r.cores(False):
            for j in range(2400):
                r.step()
                if changed is None and filt()!=initial:changed=r.time-start
                if not r.board.live:break
        del bus.read
        rows.append([name,case,original,initial,filt(),changed,len(reads),sum(a in (18,19,20,21) for a in reads),*state(r,large)[:3],int(r.board.live)])
        from collections import Counter
        for key,count in Counter(x[1:] for x in events).items():
            t=next(x[0] for x in events if x[1:]==key)
            cpu,op,pc,ra,v=key
            queues.append([name,case,cpu,op,hex(pc),hex(ra),hex(v),count,t*100])
    return rows,queues

if __name__=='__main__':
    with ProcessPoolExecutor(6) as pool,(OUT/'filter-disturbance.csv').open('w',newline='') as f,(OUT/'queue-traffic.csv').open('w',newline='') as g:
        a,b=[csv.writer(x,lineterminator='\n') for x in (f,g)]
        a.writerow('build case original initial final first_change_ms reads port_reads RF1 KIN KOUT live'.split())
        b.writerow('build case cpu op pc ra value count first_us'.split())
        for rows,queues in pool.map(run,jobs(Path(sys.argv[1]))):
            a.writerows(rows)
            b.writerows(queues)
            f.flush()
            g.flush()

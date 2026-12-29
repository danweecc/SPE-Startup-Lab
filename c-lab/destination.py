"""Offline CPU1 data-watch replay. Never edits a package or guest RAM."""
from stock_pickup import Checkpoint, keyed, state, jobs, OUT, csv, Path, ProcessPoolExecutor, sys
from unicorn import UC_HOOK_MEM_WRITE,UC_HOOK_MEM_READ,UC_MEM_WRITE
from unicorn.mips_const import UC_MIPS_REG_PC

def run(job):
    name=job[1]
    r=keyed(job)
    m=r.m
    band=m.rf['band']
    row=(band+2)&~1
    def load(addr,n=4):return int.from_bytes(m.u.mem_read(addr,n),'little')
    with (OUT/'ic1.csv').open() as f:
        freq=next(int(x['frequency'],16) for x in csv.DictReader(f) if x['build']==name)
    with (OUT/'stock-pickup.csv').open() as f:
        times={int(x['target']):int(x['route_us']) for x in csv.DictReader(f) if x['build']==name and x['case']=='control'}
    def route():return state(r,name.endswith('.pk1'))[5:10]
    base=Checkpoint(r)
    start=r.elapsed
    def hook(u,op,addr,size,value,_):
        if addr not in (band,row):return
        k='band' if addr==band else 'row'
        if op!=UC_MEM_WRITE and k=='band':return
        val=value if op==UC_MEM_WRITE else load(addr,size)
        pc=u.reg_read(UC_MIPS_REG_PC)-0x9d000000
        event=(k,op==UC_MEM_WRITE,pc,val)
        if op==UC_MEM_WRITE or event not in seen:
            seen.add(event)
            log.append([(r.elapsed-start)//36+100,k,'write' if op==UC_MEM_WRITE else 'read',hex(pc),val,load(freq)])
    m.u.hook_add(UC_HOOK_MEM_WRITE|UC_HOOK_MEM_READ,hook,begin=band,end=row+1)
    m.u.ctl_flush_tb()
    pin_rows=[]
    summaries=[]
    events=[]
    for target in (7160,14060):
        us=times[target]
        if us<0:continue
        for case in ('control','loss','back','third','repeat','mid','direct'):
            base.restore()
            assert r.elapsed==start
            log=[]
            seen=set()
            q=r.plant
            q.khz=3600 if case=='direct' else target
            previous=route()
            old=load(row,2)
            changes=[]
            interlocks=[]
            last=None
            with r.cores(False):
                for j in range(8500):
                    t=j*100-us
                    if t==-10000:
                        if case=='loss':q.forward=False;m.adc[4]=0
                        if case=='back':q.khz=7140
                        if case in ('third','repeat'):q.khz=21200
                    if case=='mid' and t==100:q.khz=3600
                    if case=='repeat':
                        if t==10000:q.khz=7140
                        if t==35000:q.khz=0
                        if t==45000:q.khz=14060
                        if t==80000:q.khz=7140
                    r.step()
                    pins=state(r,name.endswith('.pk1'))
                    now=pins[5:10]
                    masks=tuple(m.i2c.word(a) for a in (32,33,34))
                    signals=(*pins[:5],m.lines[6]&3,m.pots[0],r.p.lines[1]>>14&3,*masks)
                    if signals!=last:
                        interlocks.append([(j+1)*100,*signals])
                        last=signals
                    if previous!=now:
                        changes.append([(j+1)*100,load(row,2),load(freq),*now])
                        previous=now
            if case=='control':assert changes and changes[0][0]==us,(name,target,changes[:1],us)
            summary=[name,target,case,hex(freq),hex(band),hex(row),old,us,len(changes),
                     *(changes[0] if changes else [-1]*8),load(freq),load(band,1),load(row,2),*route()]
            summaries.append(summary)
            events.extend([[name,target,case,*x] for x in log])
            if case!='loss':
                pin_rows.extend([[name,target,case,*x] for x in interlocks])
    return summaries,events,pin_rows

if __name__=='__main__':
    from contextlib import ExitStack
    with ExitStack() as stack:
        pool=stack.enter_context(ProcessPoolExecutor(8))
        writers=[]
        for path,header in [('destination','freq_addr band_addr row_addr old_row baseline_us nchanges first_us first_row first_khz L C side filter ant final_khz final_band final_row end_L end_C end_side end_filter end_ant'),('destination-ram','us field op pc value khz'),('destination-io','us RF1 KIN KOUT RF0 RA7 ALC P0 mask E20 E21 E22')]:
            f=stack.enter_context((OUT/(path+'.csv')).open('w',newline=''))
            w=csv.writer(f,lineterminator='\n')
            w.writerow(('build target case '+header).split())
            writers.append((w,f))
        for results in pool.map(run,jobs(Path(sys.argv[1]))):
            for (w,f),rows in zip(writers,results):
                w.writerows(rows)
                f.flush()

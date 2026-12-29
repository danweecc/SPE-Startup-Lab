"""Record request and band stores without modifying either guest."""
from stock_pickup import keyed, state, jobs, OUT, csv, sys, Path, ProcessPoolExecutor, Checkpoint
from unicorn import UC_HOOK_MEM_WRITE
from unicorn.mips_const import UC_MIPS_REG_PC, UC_MIPS_REG_GP
from filter_layout import layout

def run(job):
    name=job[1]
    bandpc,req,clears=layout(job)
    r=keyed(job)
    m=r.m
    band=m.rf['band']
    with (OUT/'destination.csv').open() as f:
        row=next(x for x in csv.DictReader(f) if x['build']==name and x['target']=='14060' and x['case']=='mid')
    first=int(row['baseline_us'])//100
    base=Checkpoint(r)
    gp=m.u.reg_read(UC_MIPS_REG_GP)
    def hook(u,op,a,n,v,_):
        pc=u.reg_read(UC_MIPS_REG_PC)&0xfffff
        events.append((j*100+100,hex(pc),hex(a),int.from_bytes(u.mem_read(a,n),'little'),v))
    m.u.hook_add(UC_HOOK_MEM_WRITE,hook,begin=band,end=band)
    if req:
        addr=(gp+int.from_bytes(m.u.mem_read(0x1d000000+req,2),'little'))&65535
        m.u.hook_add(UC_HOOK_MEM_WRITE,hook,begin=addr,end=addr)
    m.u.ctl_flush_tb()
    log=[]
    for d in (1,250):
        base.restore()
        events=[]
        r.plant.khz=14060
        with r.cores(False):
            for j in range(first+8000+d):
                if j==first+d:r.plant.khz=3600
                r.step()
        result=state(r,name.endswith('.pk1'))[8]
        for event in events:
            log.append([name,d*100,result,hex(bandpc),hex(req) if req else '',*event])
    return log

if __name__=='__main__':
    with ProcessPoolExecutor(7) as pool,(OUT/'filter-access.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('build delay_us filter band_pc candidate_pc us pc addr before after'.split())
        for data in pool.map(run,jobs(Path(sys.argv[1]))):
            w.writerows(data)
            f.flush()

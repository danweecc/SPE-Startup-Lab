"""Compare returning to the initial ATU row with a fresh request during a pending switch."""
from stock_pickup import keyed,state,jobs,OUT,csv,sys,Path,ProcessPoolExecutor,Checkpoint
from unicorn import UC_HOOK_MEM_WRITE
from unicorn.mips_const import UC_MIPS_REG_GP,UC_MIPS_REG_PC

def run(job):
    name=job[1]
    with (OUT/'destination.csv').open() as f:
        control=next((x for x in csv.DictReader(f) if x['build']==name and x['target']=='7160' and x['case']=='control'),None)
    if not control:return []
    first=int(control['baseline_us'])//100
    row=int(control['row_addr'],16)
    with (OUT/'filter-sites.csv').open() as f:
        site=next(x for x in csv.DictReader(f) if x['build']==name)
    req=int(site['request_ram'] or '0',16)
    r=keyed(job)
    m=r.m
    base=Checkpoint(r)
    gp=m.u.reg_read(UC_MIPS_REG_GP)
    def imm(pc):
        return int.from_bytes(m.u.mem_read(0x1d000000+pc,2),'little')
    q=imm(0x1840)
    head=(gp+imm(0x1844))&65535
    def hook(u,op,a,n,v,_):
        pc=u.reg_read(UC_MIPS_REG_PC)&0xfffff
        if pc==0x1850:
            size=((a-q)//2-u.mem_read(head,1)[0])&63
            depths.append(size)
            if v==3:events.append((j+1)*100)
        elif a==req:requests.append(f'{(j+1)*100}:{pc:x}={v}')
    m.u.hook_add(UC_HOOK_MEM_WRITE,hook,begin=q,end=q+127)
    if req:m.u.hook_add(UC_HOOK_MEM_WRITE,hook,begin=req,end=req)
    m.u.ctl_flush_tb()
    out=[]
    for delta in (-100,1600):
        base.restore()
        large=name.endswith('.pk1')
        orig=state(r,large)[5:10]
        r.plant.khz=7160
        depths,requests,events=[],[],[]
        with r.cores(False):
            for j in range(16000):
                if j==first+delta:r.plant.khz=7140
                r.step()
        after=state(r,large)[5:10]
        out.append([name,delta*100,control['old_row'],m.c.get(row)&65535,*orig[:2],*after[:2],
                    int(orig==after),' '.join(requests),' '.join(map(str,events)),max(depths,default=-1),depths.count(63)])
    return out
if __name__=='__main__':
    with ProcessPoolExecutor(7) as pool,(OUT/'atu-request.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('build delta_us old_row final_row old_L old_C L C match requests event3_us max_before full'.split())
        for data in pool.map(run,jobs(Path(sys.argv[1]))):
            w.writerows(data)
            f.flush()

"""Count CPU1 event-3 queue stores and corresponding filter output changes."""
from stock_pickup import keyed, jobs, OUT, csv, sys, Path, ProcessPoolExecutor, Checkpoint
from unicorn import UC_HOOK_MEM_WRITE
from unicorn.mips_const import UC_MIPS_REG_PC

def run(job):
    name=job[1]
    with (OUT/'filter-sites.csv').open() as f:
        site=next(x for x in csv.DictReader(f) if x['build']==name)
    if not site['dispatch_pc']:return []
    r=keyed(job)
    m=r.m
    base=Checkpoint(r)
    def word(pc):
        return int.from_bytes(m.u.mem_read(0x1d000000+pc,4),'little')
    queue=(word(int(site['dispatch_pc'],16))&0x3ffffff)*4 & 0xfffff
    store=queue+0x38
    assert word(store)>>26==41
    addr=word(queue+0x28)&65535
    def hook(u,op,a,n,v,_):
        if v==3 and u.reg_read(UC_MIPS_REG_PC)&0xfffff==store:
            log.append([name,d*100,j*100+100,'event',hex(store),hex(a),v])
    m.u.hook_add(UC_HOOK_MEM_WRITE,hook,begin=addr,end=addr+127)
    m.u.ctl_flush_tb()
    with (OUT/'destination.csv').open() as f:
        first=int(next(x['baseline_us'] for x in csv.DictReader(f) if x['build']==name and x['target']=='14060' and x['case']=='mid'))//100
    log=[]
    for d in (1,250):
        base.restore()
        r.plant.khz=14060
        last=m.i2c.word(34)
        with r.cores(False):
            for j in range(8500):
                if j==first+d:r.plant.khz=3600
                r.step()
                current=m.i2c.word(34)
                if current!=last:
                    log.append([name,d*100,j*100+100,'output','','0x22',current])
                    last=current
    return log
if __name__=='__main__':
    with ProcessPoolExecutor(7) as pool,(OUT/'filter-queue.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('build delay_us us kind pc address value'.split())
        for data in pool.map(run,jobs(Path(sys.argv[1]))):
            w.writerows(data)
            f.flush()

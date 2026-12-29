"""Original interband state timings under independent synthetic PA feedback."""
from stock_pickup import keyed, state, jobs, OUT, csv, sys, Path, ProcessPoolExecutor, Checkpoint
from unicorn.mips_const import UC_MIPS_REG_GP

def run(job):
    name=job[1]
    r=keyed(job)
    m,p=r.m,r.p
    large=name.endswith('.pk1')
    gp=m.u.reg_read(UC_MIPS_REG_GP)
    def var(pc):
        return (gp+int.from_bytes(m.u.mem_read(0x1d000000+pc,2),'little'))&65535
    tail,head=var(0x1818),var(0x1844)
    base=Checkpoint(r)
    rows=[]
    for mode in ('held','zero','ramp','quiet','adjacent'):
        base.restore()
        r.plant.khz=7160 if mode=='adjacent' else 14060
        first=state(r,large)
        previous=first
        edges=[[] for _ in range(8)]
        depth=0
        with r.cores(False):
            for j in range(5600):
                if j>=950:
                    if mode=='ramp':p.adc[1]=max(0,500-(j-950)//4)
                    if mode=='zero':p.adc[1]=0
                    if mode=='quiet':
                        m.adc[:5]=[0]*5
                        m.adc[8]=0
                        p.adc[2]=512 if name.endswith(('pk4','pk5')) else 0
                r.step()
                now=state(r,large)
                for index in range(8):
                    k=(0,1,2,3,4,8,5,6)[index]
                    if now[k]!=previous[k]:
                        edges[index].append((j+1)*100)
                if j%5==0:
                    depth=max(depth,(m.u.mem_read(tail,1)[0]-m.u.mem_read(head,1)[0])&63)
                previous=now
        rows.append([name,mode,*[' '.join(map(str,x)) for x in edges],now[8],depth])
    return rows

if __name__=='__main__':
    with ProcessPoolExecutor(7) as pool,(OUT/'switch-period.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('build mode RF1 KIN KOUT RF0 RA7 filter L C final_filter sampled_depth'.split())
        for data in pool.map(run,jobs(Path(sys.argv[1]))):
            w.writerows(data)
            f.flush()

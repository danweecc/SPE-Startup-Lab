"""CPU1 and CPU2 byte-write inventory with offline switching probes."""
from collections import defaultdict
from struct import iter_unpack
from unicorn.mips_const import UC_MIPS_REG_GP
from stock_pickup import keyed,jobs,OUT,csv,sys,Path,ProcessPoolExecutor,Checkpoint

def scan(image,chip):
    gp=chip.u.reg_read(UC_MIPS_REG_GP)&65535
    sites=defaultdict(lambda:[[],[],[]])
    unresolved=0
    for i,(w,) in enumerate(iter_unpack('<I',image)):
        op=w>>26
        if op not in (32,36,40):continue
        if (w>>21)&31!=28:
            unresolved+=op==40
            continue
        a=(gp+(w&65535))&65535
        k=0 if op!=40 else 1 if not w&0x1f0000 else 2
        sites[a][k].append(i*4)
    return sites,unresolved

def run(job):
    r=keyed(job)
    snap=Checkpoint(r)
    out=[]
    observations=[]
    probes=[]
    for side,(chip,image) in enumerate(zip((r.m,r.p),r.images),1):
        sites,unknown=scan(image,chip)
        probes.append([a for a,(reads,zero,other) in sites.items() if reads and zero and other])
        for a,(loads,zero,other) in sites.items():
            if zero or other:
                out.append([job[1],side,hex(a),unknown,*[' '.join(map(hex,x)) for x in (loads,zero,other)]])
    for case in ('double','power','ant','reflection'):
        snap.restore()
        old=[bytes(chip.u.mem_read(0,max(addrs)+1)) for chip,addrs in zip((r.m,r.p),probes)]
        sets=defaultdict(int)
        clears=defaultdict(int)
        repeats=defaultdict(int)
        if case=='double':r.plant.khz=14060
        if case in ('power','ant'):
            r.setptt(0)
            r.plant.forward=r.plant.drive=False
            r.m.adc[:5]=[0]*5
            r.m.adc[8]=0
        with r.cores(False):
            for j in range(6500):
                if case=='double' and j==2416:r.plant.khz=3600
                if case=='reflection' and j==1200:r.m.adc[1]=r.m.adc[3]=175
                if case in ('power','ant') and j in (1500,3400):r.press(11 if case=='power' else 4,hold=90)
                r.step()
                if j%5==4:
                    for i,chip in enumerate((r.m,r.p)):
                        before=old[i]
                        after=bytes(chip.u.mem_read(0,len(before)))
                        for a in probes[i]:
                            if before[a]==after[a]:continue
                            k=(i+1,a)
                            if not after[a]:clears[k]+=1
                            elif before[a]:repeats[k]+=1
                            else:sets[k]+=1
                        old[i]=after
        for side,a in sorted(set(sets)|set(clears)|set(repeats)):
            observations.append([job[1],case,side,hex(a),sets[side,a],clears[side,a],repeats[side,a]])
    return out,observations
if __name__=='__main__':
    if len(sys.argv)>2:
        print(list(map(len,run(list(jobs(Path(sys.argv[1])))[int(sys.argv[2])]))))
    else:
        with ProcessPoolExecutor(6) as pool,(OUT/'flag-sites.csv').open('w',newline='') as f,(OUT/'flag-observed.csv').open('w',newline='') as g:
            a,b=(csv.writer(x,lineterminator='\n') for x in (f,g))
            a.writerow('build cpu address non_gp_stores reads clear_sites other_stores'.split())
            b.writerow('build case cpu address assertions clears nonzero_change'.split())
            for x,y in pool.map(run,jobs(Path(sys.argv[1]))):
                a.writerows(x)
                b.writerows(y)

"""Move shared pickup loss toward the reference first route update."""
from stock_pickup import *

def cutoff(job):
    r=keyed(job)
    name=job[1]
    m=r.m
    with (OUT/'stock-pickup.csv').open() as f:
        cases=[(int(x['target']),int(x['route_us'])) for x in csv.DictReader(f)
               if x['build']==name and x['case']=='control' and int(x['route_us'])>0]
    with (OUT/'ic1.csv').open() as f:
        addr=next(int(x['frequency'],16) for x in csv.DictReader(f) if x['build']==name)
    def pins():
        return state(r,name.endswith('.pk1'))[5:10]
    base=Checkpoint(r)
    rows=[]
    for target,us in cases:
        base.restore()
        r.plant.khz=target
        initial=pins()
        with r.cores(False):
            for _ in range(us//100-500):r.step()
        before=Checkpoint(r)
        for lead in (500,200,100,50,10,1,0):
            before.restore()
            changed=-1
            khz=-1
            with r.cores(False):
                for j in range(-500,1000):
                    if lead and j==-lead:
                        r.plant.forward=False
                        m.adc[4]=0
                    r.step()
                    if pins()!=initial:
                        changed=us+(j+1)*100
                        khz=int.from_bytes(m.u.mem_read(addr,4),'little')
                        break
            if not lead:assert changed==us,(name,changed,us)
            rows.append([name,target,us,lead*100,changed,khz])
    return rows

if __name__=='__main__':
    with ProcessPoolExecutor(8) as pool,(OUT/'pickup-cutoff.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('build target nominal_us lead_us route_us route_khz'.split())
        for rows in pool.map(cutoff,jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()

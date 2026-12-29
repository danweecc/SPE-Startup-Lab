"""Continue stock keyed replay using a matched, filter-dependent ADC fixture."""
from stock_pickup import keyed,state,jobs,OUT,csv,sys,Path,ProcessPoolExecutor,Checkpoint
from analog_rf import FilterRF

def run(job):
    name=job[1]
    large=name.endswith('.pk1')
    r=keyed(job)
    with (OUT/'destination.csv').open() as f:
        first=int(next(x['baseline_us'] for x in csv.DictReader(f) if x['build']==name and x['target']=='14060' and x['case']=='mid'))//100
    base=Checkpoint(r)
    data=[]
    for k in (3600,28500):
        for d in (1,250):
            base.restore()
            r.plant.khz=14060
            model=FilterRF()
            with r.cores(False):
                for j in range(10500):
                    if j==first+d:r.plant.khz=k
                    if j>=8500:
                        s=state(r,large)
                        power=90 if not s[0] and s[1] and s[2] else 0
                        v=model.sample(r.m,large,k,power,8,0.1)
                        if j in (8500,8599,10499):
                            data.append([name,k,d*100,(j-8499)*100,s[8],power,*v[:4],s[0],s[1],s[2]])
                    r.step()
    return data

if __name__=='__main__':
    with ProcessPoolExecutor(6) as pool,(OUT/'filter-response.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('build khz delay_us elapsed_us filter watts AN0 AN1 AN2 AN3 RF1 KIN KOUT'.split())
        for data in pool.map(run,jobs(Path(sys.argv[1]))):
            w.writerows(data)
            f.flush()

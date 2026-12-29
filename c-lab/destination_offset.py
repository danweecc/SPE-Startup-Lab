"""Sweep the second frequency's offset using the uninstrumented original pair."""
from stock_pickup import keyed,state,jobs,OUT,csv,sys,Path,ProcessPoolExecutor,Checkpoint

def run(job):
    name=job[1]
    r=keyed(job)
    m=r.m
    with (OUT/'destination.csv').open() as f:
        rows={x['case']:x for x in csv.DictReader(f) if x['build']==name and x['target']=='14060'}
    a=int(rows['mid']['row_addr'],16)
    r.plant.khz=14060
    first=int(rows['mid']['baseline_us'])//100
    with r.cores(False):
        for _ in range(first-100):r.step()
    base=Checkpoint(r)
    results=[]
    for delay in (-100,1,250,500,1000,2000,4000):
        base.restore()
        with r.cores(False):
            for j in range(-100,delay+8000):
                if j==delay:r.plant.khz=3600
                r.step()
        s=state(r,name.endswith('.pk1'))
        row=m.c.get(a)&65535
        results.append([name,delay*100,row,rows['direct']['final_row'],s[8],rows['direct']['end_filter'],s[0],s[4]])
    return results

if __name__=='__main__':
    with ProcessPoolExecutor(8) as pool,(OUT/'destination-offset.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('build offset_us row desired_row filter desired_filter bias_off ra7'.split())
        for rows in pool.map(run,jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()

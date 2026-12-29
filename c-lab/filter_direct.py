from stock_pickup import keyed,state,jobs,OUT,csv,sys,Path,ProcessPoolExecutor,Checkpoint
def run(job):
    name=job[1]
    r=keyed(job)
    base=Checkpoint(r)
    data=[]
    for ix,k in enumerate((1850,3600,7140,10120,14060,18100,21200,24900,28500,50500,5350)):
        base.restore()
        r.plant.khz=k
        with r.cores(False):
            for j in range(7000):r.step()
        data.append([name,ix,k,r.m.u.mem_read(r.m.rf['band'],1)[0],state(r,name.endswith('.pk1'))[8]])
    return data
if __name__=='__main__':
    with ProcessPoolExecutor(8) as pool,(OUT/'filter-direct.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('build index khz band filter'.split())
        for data in pool.map(run,jobs(Path(sys.argv[1]))):
            w.writerows(data)
            f.flush()

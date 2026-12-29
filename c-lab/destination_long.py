"""Independent stock replay without RAM hooks. Synthetic input, CAT off."""
from stock_pickup import keyed,state,jobs,OUT,csv,sys,Path,ProcessPoolExecutor

def run(job):
    name=job[1]
    r=keyed(job)
    m=r.m
    with (OUT/'destination.csv').open() as f:
        rows={x['case']:x for x in csv.DictReader(f) if x['build']==name and x['target']=='14060'}
    a=int(rows['mid']['row_addr'],16)
    def signature(case):
        return tuple(int(rows[case]['end_'+k]) for k in 'L C side filter ant'.split())
    def observe():
        s=state(r,name.endswith('.pk1'))
        tag='final' if s[5:]==signature('direct') else 'old' if s[5:]==signature('control') else 'other'
        return [tag,m.c.get(a)&65535,s[0],s[1],s[2],s[4],r.p.lines[1]>>14&3,s[8]]
    r.plant.khz=14060
    when=int(rows['mid']['baseline_us'])//100+1
    results=[]
    with r.cores(False):
        for j in range(45000):
            if j==when:r.plant.khz=3600
            if j in (30000,35000):
                on=j==35000
                r.setptt(int(on))
                r.plant.forward=r.plant.drive=on
                m.adc[:5]=[180,8,180,8,100] if on else [0]*5
                m.adc[8]=180 if on else 0
            r.step()
            if j+1 in (8500,15000,30000,35000,45000):
                results.append([name,(j+1)//10,*observe(),' '.join(m.screen()).strip()[:60]])
    return results

if __name__=='__main__':
    with ProcessPoolExecutor(8) as pool,(OUT/'destination-long.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('build ms route row bias_off kin kout ra7 mask filter lcd'.split())
        for rows in pool.map(run,jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()

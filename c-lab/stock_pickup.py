"""Offline paired stock applications. No writes to the input packages."""
import csv,sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from rf_gate import keyed, state, jobs, Checkpoint
from capture_load import OUT

FIELDS='bias_off kin kout rf0 ra7 L C placement filter antenna selector'.split()
CASES='control an4_low counter_loss pickup_loss all_low late_loss'.split()

def run(job):
    _,name,*_=job
    r=keyed(job)
    m=r.m
    large=name.endswith('.pk1')
    with (OUT/'ic1.csv').open() as f:
        addr=next(int(x['frequency'],16) for x in csv.DictReader(f) if x['build']==name)
    def freq():
        return int.from_bytes(m.u.mem_read(addr,4),'little')
    def pins():
        return (*state(r,large),m.lines[3]>>7&1)
    cp=Checkpoint(r)
    records=[]
    for target in (7160,14060):
        for case in CASES:
            cp.restore()
            q=r.plant
            q.khz=target
            initial=pins()
            assert q.forward and q.drive and m.adc[4] and freq()==7140,(name,case,freq())
            first=[-1]*len(FIELDS)
            sample=None
            with r.cores(False):
                for j in range(4500):
                    if j==0 or (case=='late_loss' and j==300):
                        if case in ('an4_low','pickup_loss','all_low') or j==300:m.adc[4]=0
                        if case in ('counter_loss','pickup_loss','all_low') or j==300:q.forward=False
                        if case=='all_low':m.adc[:4]=[0]*4;m.adc[8]=0
                    r.step()
                    p=pins()
                    if p!=initial:
                        for k,v in enumerate(p):
                            if initial[k]!=v and first[k]<0:first[k]=(j+1)*100
                        if sample is None and p[5:10]!=initial[5:10]:
                            sample=[(j+1)*100,freq(),p[0],p[1],p[2],p[-1],r.p.lines[1]>>14&3,m.adc[4]]
            records.append([name,target,case,freq(),*first,*(sample or [-1]*8)])
    return records

if __name__=='__main__':
    with ProcessPoolExecutor(8) as pool,(OUT/'stock-pickup.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['build','target','case','final_khz',*[k+'_us' for k in FIELDS],
                    'route_us','route_khz','bias_off','kin','kout','selector','mask','an4'])
        for rows in pool.map(run,jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()

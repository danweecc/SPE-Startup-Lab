from stock_pickup import Checkpoint, keyed, jobs, OUT, csv, Path, ProcessPoolExecutor, sys

def compare(job):
    r=keyed(job)
    m=r.m
    base=Checkpoint(r)
    rows=[]
    for case in ('steady','loss','restore'):
        base.restore()
        old=m.lines[5]>>1&1
        changes=[]
        with r.cores(False):
            for j in range(4500):
                r.plant.forward=case=='steady' or (case=='restore' and j>=1500)
                r.step()
                b=m.lines[5]>>1&1
                if b!=old:
                    changes.append(f'{(j+1)*100}={b}')
                    old=b
        rows.append([job[1],case,' '.join(changes),old])
    return rows

if __name__=='__main__':
    with ProcessPoolExecutor(7) as pool,(OUT/'pickup-rf1.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('build case transitions_us final_rf1'.split())
        for rows in pool.map(compare,jobs(Path(sys.argv[1]))):
            w.writerows(rows)

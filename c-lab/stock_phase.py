"""One complete nominal slot slip after startup, plus matched control."""
from stock_clocks import jobs,configured,PLL,Path,sys,csv,ProcessPoolExecutor


def trial(task):
    job,s=task
    r=configured(job,cat=True,tuner=True)
    r.set_clocks(PLL(ppm=s),PLL(ppm=-s))
    r.advance(3000)
    lost=r.lost
    start=len(r.trace)
    r.advance(12000)
    a,b=r.clocks
    frames=list(r.trace)[start:]
    valid=[x for x in frames if all(x[-2:])]
    assert valid and a.count==r.m.now and b.count==r.p.now
    return [job[0],job[1],s,a.count-b.count,r.m.irqs[0],r.p.irqs[0],len(valid),
            len(frames)-len(valid),r.lost-lost,sum(x[7]>1 for x in frames),
            sum(x[6]==0 for x in valid),sum(x[6]>1 for x in valid),
            max(y[1]-x[1] for x,y in zip(valid,valid[1:])),r.time-valid[-1][1],
            ' '.join(' '.join(r.m.screen()).split())[:48]]


if __name__=='__main__':
    with ProcessPoolExecutor(9) as pool,open(sys.argv[2],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id build ppm1 relative_count irq1 irq2 enabled disabled unread master_multiple slave_empty slave_multiple max_gap_ms final_gap_ms lcd'.split())
        for row in pool.map(trial,[(j,s) for j in jobs(Path(sys.argv[1])) for s in (0,-30,30)]):
            w.writerow(row)
            f.flush()

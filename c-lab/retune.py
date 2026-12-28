"""Virtual 3552 kHz retune with a populated memory, including early RF loss."""
from sweep_pair import jobs, Path, sys, csv, ProcessPoolExecutor, Sweep, stock_start, select_band, run, Live
from plant import network,swr


def trial(task):
    job,path=task
    base=stock_start(job)
    z=Sweep(path).impedance(3552)
    out=[]
    for l,c,side,stop in [(4,22,0,None),(75,187,1,None),(4,22,0,1200), (45,170,1,None), (45,170,1,1200)]:
        r=base.restore()
        m=r.m
        a=0x10454
        m.ee[a:a+3]=bytes([l,c,side<<6])
        with r.cores(False):
            select_band(r,1,3552)
            initial=m.i2c.decode()
            v=run(Live(r),3552,z,60000,power=5,loss_after=stop)
        out.append([job[0],l,c,side,round(swr(network(3552,z,l,c,side)),5),stop,initial['L'],initial['C'],
                    *[v[k] for k in 'exit_state min_search_SWR final_SWR stop_ms transitions ee_writes changed_bytes'.split()],
                    *m.ee[a:a+3]])
    return out


if __name__=='__main__':
    tasks=[(j,sys.argv[2]) for j in jobs(Path(sys.argv[1])) if j[0] in (0,2,6,25,34,35)]
    with ProcessPoolExecutor(3) as pool,open(sys.argv[3],'w',newline='') as dst:
        w=csv.writer(dst,lineterminator='\n')
        w.writerow('id L C side theoretical loss_ms loaded_L loaded_C state best final ms transitions writes changed L_after C_after high_after'.split())
        for rows in pool.map(trial,tasks):
            w.writerows(rows)
            dst.flush()

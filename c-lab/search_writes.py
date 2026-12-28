"""Measure the real write payload and best observed match at 3552 kHz."""
from sweep_pair import jobs, Path, sys, csv, ProcessPoolExecutor, Sweep, stock_start, select_band, run, Live


def trial(task):
    job,path=task
    r=stock_start(job).restore()
    with r.cores(False):
        select_band(r,1,3552)
        v=run(Live(r),3552,Sweep(path).impedance(3552),60000,power=5)
    return [job[0],job[1],*[v[k] for k in 'exit_state bare_SWR min_search_SWR final_SWR stop_ms transitions ee_writes changed_bytes L C side'.split()],
            ' '.join(f'{a}/{old:02x}/{new:02x}' for _,a,old,new in r.m.changes)]


if __name__=='__main__':
    with ProcessPoolExecutor(6) as pool,open(sys.argv[3],'w',newline='') as dst:
        w=csv.writer(dst,lineterminator='\n')
        w.writerow('id file state bare best final ms transitions writes changed L C side address_old_new'.split())
        for row in pool.map(trial,[(j,sys.argv[2]) for j in jobs(Path(sys.argv[1]))]):
            w.writerow(row)
            dst.flush()

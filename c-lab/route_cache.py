"""Isolated counterfactual in disposable RAM, never change a physical unit."""
from sweep_pair import stock_start, jobs, Path, sys, csv, ProcessPoolExecutor, select_band


def test(job):
    base=stock_start(job)
    results=[]
    for offset in (0,2,8):
        for f in (5080,5118,5130):
            r=base.restore()
            m=r.m
            b=m.rf['band']
            def state():
                return [m.c.get(b+k)&65535 for k in (2,8)]
            initial=state()
            if offset:
                m.u.mem_write(b+offset,bytes([(initial[1 if offset==8 else 0]+1)&255]))
            with r.cores(False):
                try:
                    select_band(r,10,f)
                except RuntimeError:
                    pass
            results.append([job[0],hex(b),*initial,offset,f,m.c.get(m.rf['freq'][0]),m.c.get(b)&255,*state()])
    return results


if __name__=='__main__':
    with ProcessPoolExecutor(5) as pool,open(sys.argv[2],'w',newline='') as dst:
        w=csv.writer(dst,lineterminator='\n')
        w.writerow('profile band_ram initial2 initial8 increment_offset khz reported band final2 final8'.split())
        for rows in pool.map(test,[j for j in jobs(Path(sys.argv[1])) if j[0] in (4,5,10,26,27)]):
            w.writerows(rows)
            dst.flush()

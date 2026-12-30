"""Compare actual stock ATU activity. Synthetic loads and fresh virtual EEPROM."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import csv,sys
from flash import stock_catalog
from efhw_bench import jobs,stock_start,stock
from checkpoint import Checkpoint


def run(args):
    path,order=args
    job=next(jobs(path))
    saved=stock_start(job)
    preferred=saved.rig.m.rf['ptt_first']
    saved.rig.m.rf['ptt_first']=order=='ptt-first'
    saved=Checkpoint(saved.rig)
    assert saved.restore().m.rf['ptt_first']==(order=='ptt-first')
    rows=[]
    for band,f in ((0,1850),(2,7025),(4,14050)):
        z=50+30j
        history=[]
        def trace(r,ms,state,command):
            if r.plant.forward and state<9:
                lc=tuple(r.plant.lc)
                if not history or history[-1]!=lc:
                    history.append(lc)
        v=stock(saved,band,f,z,web_bridge=True,response="combined",trace=trace)
        if preferred == (order == 'ptt-first'):
            assert v[0] == 9 and v[6] == 3, (path, order, f, v)
        else:
            assert v[0] == 15 and v[4] == v[6] == 0, (path, order, f, v)
        rows.append([job[0],job[1],order,f,v[0],v[2],v[3],v[4],v[6],*v[-3:],
                     ' '.join('/'.join(map(str,x)) for x in history[:6])])
        print(rows[-1],flush=True)
    return rows


if __name__=='__main__':
    root=Path(sys.argv[1])
    paths=[next(root.rglob(x['name'])) for x in stock_catalog()[38:45]]
    with ProcessPoolExecutor(9) as pool,open(sys.argv[2],'w',newline='') as dst:
        w=csv.writer(dst,lineterminator='\n')
        w.writerow('id build order khz state ms swr transitions writes L C side first_contacts'.split())
        for rows in pool.map(run,[(p,o) for o in ('tune-first','ptt-first') for p in paths]):
            w.writerows(rows)
            dst.flush()

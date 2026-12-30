"""Check the 40 m change across the 37 available replacement profiles."""
import sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from efhw_bench import SWEEP, Sweep, replacement, ROOT, FIELDS
from efhw_search_report import verify,read,write


def run(pair):
    i,f=pair
    z=Sweep(SWEEP).impedance(f)
    result=replacement(i,f,z,graphics=True,stock_bridge='cpu1',response_seed=1)
    return [i,f,result]


if __name__=="__main__":
    previous=read(ROOT/'hardware/efhw-dynamic/runs.csv')
    old={(int(r['id']),int(r['khz'])):r for r in previous
         if r['engine']=='cpu1' and int(r['khz']) in (7025,7140)}
    rows=[]
    assert len(old)==74
    with ProcessPoolExecutor(int(sys.argv[2])) as pool:
        for i,f,v in pool.map(run,old):
            before=old[i,f]
            row=dict(zip(FIELDS,[i,before['build'],'fine',f,*[before[k] for k in ('R','X','bare')],*map(str,v)]))
            verify(row,Sweep(SWEEP).impedance(f))
            row.update(old_ms=before['ms'],old_final=before['final'],old_moves=before['transitions'])
            rows.append(row)
            print(i,f,row['state'],row['final'],flush=True)
    write(Path(sys.argv[1])/'profiles.csv',rows)

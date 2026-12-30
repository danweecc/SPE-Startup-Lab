"""Run the revised CPU1 using raw bridge samples on every AUTO profile."""
from concurrent.futures import ProcessPoolExecutor
import csv
import sys
from efhw_points import points,replacement,FIELDS
from plant import swr


def trial(task):
    i,f,z=task
    v=replacement(i,f,z,graphics=True,stock_bridge="cpu1",response_seed=1)
    assert v[1]=='saved' or not v[6]
    return [i,f,round(swr(z),6),*v]


if __name__=='__main__':
    tasks=[(i,f,z) for _,_,_,f,z in points() if f in (29143,50100,53062) for i in range(37)]
    with ProcessPoolExecutor(int(sys.argv[2])) as pool,open(sys.argv[1],'w',newline='') as dst:
        w=csv.writer(dst,lineterminator='\n')
        w.writerow(['id','khz','bare',*FIELDS[7:]])
        for row in pool.map(trial,tasks):
            w.writerow(row)
            dst.flush()

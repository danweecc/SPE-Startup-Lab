"""Compare the transaction result before and after changing the page lookup."""
import build,csv,hashlib,sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from cycle_model import workload


def snapshot(i,path):
    build.OUT=Path(path)
    r=workload(i)
    old=bytes(r.m.ee)
    r.advance(320)
    ee=bytes(r.m.ee)
    return [sum(a!=b for a,b in zip(old,ee)),hashlib.sha256(ee).hexdigest(),
            r.get(132),r.get(141),r.m.report()['fault'],r.p.report()['fault']]


def compare(i):
    a=snapshot(i,sys.argv[1])
    b=snapshot(i,sys.argv[2])
    assert a==b and not any(b[-2:]),(i,a,b)
    return [i,*b]


if __name__=='__main__':
    with ProcessPoolExecutor(6) as pool,open(sys.argv[3],'w',newline='') as out:
        w=csv.writer(out,lineterminator='\n')
        w.writerow('id changed_bytes ee_sha256 generation page_status fault1 fault2'.split())
        for result in pool.map(compare,range(37)):
            w.writerow(result)
            out.flush()

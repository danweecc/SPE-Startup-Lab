"""Repeat the dirty-RAM reset audit on both AUTO processors."""
import sys,csv
from concurrent.futures import ProcessPoolExecutor
from entry_audit import trial


def run(pair):
    return trial(*pair)


if __name__=='__main__':
    with ProcessPoolExecutor(4) as pool,open(sys.argv[1],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id fill vector1 vector2 feeds1 feeds2 scan1 scan2'.split())
        for row in pool.map(run,[(i,v) for i in range(37) for v in (85,170,255)]):
            w.writerow(row)
            f.flush()

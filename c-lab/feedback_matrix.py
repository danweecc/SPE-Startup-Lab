"""Closed-loop power changes, keyed silence and restore ownership in AUTO."""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from auto_radio import trial


def check(args):
    try:
        return trial(args)
    except Exception as e:
        print(args,repr(e),flush=True)
        return None


if __name__=="__main__":
    tasks=[(i,side,1,"feedback") for i in range(37) for side in (0,1)]
    tasks.extend((i,0,1,"feedback-edit") for i in (5,6,7,8,25))
    with ProcessPoolExecutor(8) as pool, open(sys.argv[1],"w",newline="") as f:
        w=csv.writer(f)
        w.writerow("profile build input p0_start p0_end cat_first cat_next original verify".split())
        passed=0
        for row in pool.map(check,tasks):
            if row:
                w.writerow(row)
                f.flush()
                passed+=1
        assert passed==len(tasks),passed

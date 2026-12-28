"""Identify every changed calibration byte in the sparse shutdown fixture."""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from shutdown_cuts import baseline, jobs, inspect, configured


def fields(j):
    pre,post,writes,cal = baseline(j)
    rows = inspect(configured(j).m.spec["sha"],pre)["rows"]
    for a in sorted(cal):
        if pre[a] == post[a]:
            continue
        names = [x["field"] for x in rows if int(x["ee"],16) <= a < int(x["ee"],16)+len(x["raw"].split())]
        yield [j[1], hex(a), "/".join(names),pre[a],post[a]]


def run(j):
    return list(fields(j))


if __name__=="__main__":
    with open(sys.argv[2],"w",newline="") as f, ProcessPoolExecutor(4) as pool:
        w = csv.writer(f,lineterminator="\n")
        w.writerow("build addr field before after".split())
        for rows in pool.map(run,jobs(Path(sys.argv[1]))):
            w.writerows(rows)

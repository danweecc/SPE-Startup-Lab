"""Supplement the 5 W comparison with the reported 7.025 MHz radio setting."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import csv
import sys

from efhw_bench import ROOT, SWEEP, Sweep, stock_catalog, stock, stock_start, jobs, FIELDS
from plant import swr


def radio(task):
    i,path=task
    saved=stock_start(next(jobs(path)))
    z=Sweep(SWEEP).impedance(7025)
    levels=[]
    def capture(r,ms,state,network):
        if r.plant.forward:
            levels.append(r.plant.forward)
    values=stock(saved,2,7025,z,web_bridge=True,response="combined",trace=capture,power=15)
    return [i,path.name,"stock",7025,round(z.real,5),round(z.imag,5),round(swr(z),4),
            *values,round(min(levels),4),round(max(levels),4)]


if __name__=="__main__":
    extra,folder=map(Path,sys.argv[1:3])
    files={p.name:p for p in (ROOT/"firmware").rglob("*.pk?")}
    files[extra.name]=extra
    tasks=[(spec["id"],files[spec["name"]]) for spec in stock_catalog()[:38]]
    with ProcessPoolExecutor(int(sys.argv[3])) as pool, (folder/"radio.csv").open("w",newline="") as out:
        w=csv.writer(out,lineterminator="\n")
        w.writerow([*FIELDS,"min_W","max_W"])
        for row in pool.map(radio,tasks):
            w.writerow(row)
            out.flush()

"""Trace stock June 2026 1.3K endpoints and actual virtual EEPROM writes."""
from efhw_bench import ROOT, SWEEP, Sweep, jobs, stock_start, stock
from plant import swr
from pathlib import Path
import csv,sys
from concurrent.futures import ProcessPoolExecutor

PKG=ROOT/'firmware/1.3K-FA/08_06_26_A_V3.pk2'

def trace(args):
    folder,mode,seed,power=args
    saved=stock_start(next(jobs(PKG)))
    z=Sweep(SWEEP).impedance(7025)
    name=f"{mode}-{seed}-{power}"
    prev=None
    with (folder/(name+".csv")).open("w",newline="") as out:
        w=csv.writer(out,lineterminator="\n")
        w.writerow("ms state pass round L C side network fast100 meter100 first100 firstL firstC firstSide workL workC workSide countdown".split())
        def watch(r,ms,state,cmd):
            nonlocal prev
            g=r.m.c.get
            row=(state,g(0x3df)&255,g(0x3e0)&255,*r.plant.lc,round(swr(r.plant.z),5),
                 g(0x316)&65535,g(0x344)&65535,g(0x3d8)&65535,g(0x3de)&255,g(0x3dc)&65535,
                 g(0x3da)&255,g(0x7b2)&255,g(0x7b6)&65535,g(0x7b8)&255)
            if row!=prev:
                w.writerow((ms,*row,g(0x18d)&255))
                prev=row
        result=stock(saved,2,7025,z,web_bridge=True,response=mode,response_seed=seed,
                     power=power,trace=watch)
    print(name,result,saved.rig.m.changes[:5],flush=True)

if __name__=="__main__":
    folder=Path(sys.argv[1])
    folder.mkdir(exist_ok=True,parents=True)
    with ProcessPoolExecutor(5) as pool:
        list(pool.map(trace,[(folder,m,s,p) for m,s,p in [
            ("combined",1,15),("strong",1,15),("combined",1,5),
            ("combined",4,5),("combined",5,5)]]))

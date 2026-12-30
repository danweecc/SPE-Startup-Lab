"""Offline June V3 experiments. No hardware or real radio is accessed."""
from efhw_points import points, PKG, stock, stock_start, jobs, replacement, SWEEP, Sweep
from foldback import Foldback
from plant import swr
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import csv,sys

CURVES={"open":None,"early":(5/3,2,50),"normal":(2,2,50),
        "slow":(2,15,250),"late":(3,2,50)}


class Source:
    """Virtual source. Use the last reflected/forward measurement, never true Z."""
    def __init__(self, adaptive):
        self.adaptive=adaptive
        self.count=self.low=0
        self.next=4.6 if adaptive else 5.
        self.power=self.next

    def __call__(self,on,previous,adc):
        if on and not previous:
            self.power=self.next
            self.count+=1
            self.low+=int(self.power<5)
        if previous and self.adaptive:
            # Standby forward/reverse references for profile 7 are 52/85.
            # Only change the next pulse. The supervisor can end this search.
            self.next=4.6 if 52*adc[1]*100>=45*85*adc[0] else 5.
        return self.power


def run(task):
    folder,kind,seed,subset=task
    from build import image_dirs
    from web_builds import folder as approved
    image_dirs.set({k:approved("v0_25_0") for k in ("1","2")} if kind=='release' else {})
    sweep=Sweep(SWEEP)
    saved=stock_start(next(jobs(PKG))) if kind in CURVES else None
    if saved:
        cases=[(b,f,sweep.impedance(f)) for b,f in
               [(0,1850),(1,3600),(10,5357),(2,7025),(2,7140),(3,10120),(4,14050),(5,18100),(9,50100)]]
    elif kind in ("fine","release"):
        cases=[(b,f,z) for b,m,k,f,z in points() if m==40]
        cases.extend((2,f,sweep.impedance(f)) for f in (7025,7140))
    else:
        cases=[(0,f,sweep.impedance(f)) for f in (1850,3600,5357,7025,10120,18100,28400,50100)]
    with (folder/f"{kind}-{seed}-{subset}.csv").open("w",newline="") as out:
        w=csv.writer(out,lineterminator="\n")
        w.writerow("mode seed khz bare state result ms final moves bits writes first_ms L C side min_W pulses reduced".split())
        for b,f,z in cases[subset::(3 if kind in ("fine","release") else 1)]:
            if saved:
                watts=[]
                def capture(r,ms,state,cmd):
                    if r.plant.forward:watts.append(r.plant.forward)
                curve=CURVES[kind]
                data=stock(saved,b,f,z,web_bridge=True,response="detector",response_seed=seed,
                           trace=capture,radio=Foldback(*curve) if curve else None)
                extra=(round(min(watts),4),"","")
            else:
                source=Source(kind=="adaptive")
                data=replacement(7,f,z,graphics=True,stock_bridge="cpu1",
                                 response_seed=seed,source=source)
                extra=(4.6 if source.low else 5,source.count,source.low)
            w.writerow([kind,seed,f,round(swr(z),5),*data,*extra])
            out.flush()
    return kind,seed,subset


if __name__=="__main__":
    folder=Path(sys.argv[1])
    folder.mkdir(exist_ok=True,parents=True)
    modes=sys.argv[3:] or ["fine","release","adaptive","fixed",*CURVES]
    tasks=[(folder,kind,s,part) for s in (1,2,3) for kind in modes
           if kind not in CURVES or s==1 for part in range(3 if kind in ('fine','release') else 1)]
    with ProcessPoolExecutor(int(sys.argv[2])) as pool:
        for item in pool.map(run,tasks):print(item,flush=True)

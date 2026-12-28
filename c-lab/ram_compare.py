"""Compare the same noisy tuner probe on two locally built AUTO Full pairs."""
import csv,sys,hashlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import build
from autonomous import Pair
from oscillator import PLL
from probe_panel import PanelProbe
from thermal_rig import Cooling


def result(i,path):
    build.OUT=path
    r=Pair(i,graphics=True,journal=True,dark=bool(i%2),seeds=(91,92),events=True,
           clocks=(PLL(ppm=-30,ppm_per_c=.2),PLL(ppm=30,start_us=2500)))
    q=PanelProbe(i,dynamic=True)
    q.assign(1,82.8145+27.4115j)
    plant=Cooling()
    def drive(r,us):
        q(r,us)
        plant(r,us)
        r.clocks[0].temperature=25+plant.loss
    r.frequency_khz=14050
    r.advance(420,stimulus=drive)
    r.key(163)
    r.key(9)
    r.advance(1500,stimulus=drive)
    state=[r.m.report()['fault'],r.p.report()['fault'],r.get(132),q.pulses,q.overlap,r.m.panel_bus.flips]
    for data in (r.m.ee,r.m.tx[1],r.m.lcd):
        state.append(hashlib.sha256(bytes(data)).hexdigest())
    return state


def trial(task):
    i,base=task
    old=result(i,base)
    new=result(i,build.ROOT/'build')
    return [i,*new[:6],int(old==new),*old[:6],*[int(x==y) for x,y in zip(old[6:],new[6:])]]


if __name__=='__main__':
    with ProcessPoolExecutor(3) as pool,open(sys.argv[2],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id fault1 fault2 commits pulses overlap flips equal old_fault1 old_fault2 old_commits old_pulses old_overlap old_flips same_ee same_lab same_lcd'.split())
        for row in pool.map(trial,[(i,Path(sys.argv[1])) for i in range(37)]):
            w.writerow(row)
            f.flush()

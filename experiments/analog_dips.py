"""Program independent rail order in the offline 2K reference."""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
import csv
import sys

from aux_sequence import apply_rails, observe_rails, reference_cases
from core_matrix import jobs
from pa_supply import Settings, Supply
from rx28 import configured


def trial(args):
    j, lost = args
    r = configured(j, cat=True, tuner=True)
    b = r.board
    b.schematic = True
    r.io.set(4, True)
    b.pa_model = s = Supply(b, Settings((30,35,48), ()))
    tx = reference_cases()["tx"]
    apply_rails(r,tx)
    with r.cores(False):
        r.advance(3300)
        r.press(13)
        r.advance(4200)
        r.setptt(1)
        r.m.adc[:5] = [180,8,180,8,100]
        r.advance(4700)
    rows = []

    def stage(state, duration):
        apply_rails(r,state)
        with r.cores(False):
            r.advance(r.time+duration)
        observed = observe_rails(r,state)
        rows.append([j[1],lost,r.time-4700,int(state.plus),int(state.minus),int(state.five),
                     int(observed.reset1),int(observed.reset2),observed.rf1,observed.bias,
                     round(s.rail,2), int(s.enabled)])

    stage(tx,0)
    dip = replace(tx, **{key:False for key in lost.split("+")})
    stage(dip,10)
    r.setptt(0)
    r.m.adc[:5] = [0]*5
    stage(dip,90)
    stage(replace(dip, **{lost.split("+")[0]:True}),150)
    stage(tx,1500)
    return rows


if __name__ == "__main__":
    with ProcessPoolExecutor(3) as pool, open(sys.argv[2],"w",newline="") as f:
        w = csv.writer(f,lineterminator="\n")
        w.writerow("build lost ms plus minus five reset1 reset2 RF1 bias rail enabled".split())
        for rows in pool.map(trial, [(j,lost) for j in jobs(Path(sys.argv[1]))
                                    if j[1].endswith("pk1") for lost in
                                    ("plus","minus","five","minus+plus","plus+minus","five+minus")]):
            w.writerows(rows)
            f.flush()

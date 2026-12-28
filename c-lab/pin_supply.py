"""Offline AUTO supply fixture. Observe RF0 and selectors, never guest state."""
import csv
import math
import sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor

from autonomous import Pair, catalog


class Supply:
    def __init__(self, index, rise_ms=35, fall_ms=700):
        if min(rise_ms, fall_ms) <= 0:
            raise ValueError("Expected positive time constants")
        self.rise = rise_ms
        self.fall = fall_ms
        self.voltage = 0.0
        self.target = 0
        self.name = catalog()[index]["name"]
        self.big = self.name.endswith(".pk1")
        if self.big:
            self.levels = {3:300, 1:350, 0:480}
        else:
            path = Path(__file__).resolve().parents[1]/"hardware/power-study/power-path.csv"
            with path.open() as f:
                row = next(x for x in csv.DictReader(f) if x["build"] == self.name
                           and x["case"] == "default" and x["step"] == "0")
            volts = (360,441,503) if self.name.endswith(".pk2") else (320,380,480)
            self.levels = {int(row[k]):v for k,v in zip(("low","mid","max"),volts)}

    def __call__(self, r, us):
        enable = r.p.lines.get(5, int(not self.big)) & 1
        selection = r.p.lines.get(6, 2) & 3 if self.big else r.m.pots[1]
        self.target = self.levels.get(selection,0) if enable == self.big else 0
        tau = self.rise if self.target > self.voltage else self.fall
        self.voltage += (self.target-self.voltage)*(-math.expm1(-r.delta/(36000*tau)))
        r.p.adc[1] = round(self.voltage/0.782)


def trial(i):
    supply = Supply(i)
    r = Pair(i)
    r.advance(320,stimulus=supply)
    assert not supply.target and not r.p.adc[1]
    r.key(13)
    for tick in range(600):
        r.advance(1,stimulus=supply)
        if r.get(1004):
            break
    assert r.get(1004) and supply.target and not r.m.report()["fault"], (i,r.m.pots,supply.target,r.m.report())
    target = supply.target
    level = r.get(1004)
    r.key(13)
    r.advance(100,stimulus=supply)
    assert not supply.target and 0<supply.voltage<target and not r.get(1004)
    return [i,supply.name,level,target,(tick+1)/2,round(supply.voltage,1)]


if __name__=="__main__":
    with ProcessPoolExecutor(6) as pool,open(sys.argv[1],"w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("profile build level target_dV qualified_ms standby_50ms_dV".split())
        for row in pool.map(trial,range(37)):
            w.writerow(row)
            f.flush()

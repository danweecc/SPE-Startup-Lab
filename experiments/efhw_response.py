"""Run stock June 2026 1.3K EFHW searches with independent RF effects."""
from concurrent.futures import ProcessPoolExecutor
from itertools import groupby
from pathlib import Path
import csv
import sys

from detector import Detector
from foldback import Foldback
from efhw_lcd import Lab, PKG, ROOT, Sweep, swr, changes


def trial(task):
    mode, seed, folder = task
    lab = Lab()
    lab.install(PKG.read_bytes(), PKG.name)
    lab.running = False
    r = lab.r
    m, q = r.m, r.plant
    q.bridge_trim = True
    lab.advance(3500)
    if "CAT NONE" in str(m.screen()):
        lab.advance(9000)
    z = Sweep(ROOT/"web/sweeps/EFHW.s1p").impedance(7025)
    lab.command(dict(op="key", key=9))
    lab.advance(500)
    if mode in ("noise", "response", "detector", "combined", "strong", "adc", "ripple"):
        q.bridge_response = Detector(seed, sigma=0 if mode in ("response","ripple") else .55,
                                     ripple=0 if mode in ("response","adc") else .015)
        q.bridge_transient = mode not in ("noise","adc","ripple")
    if mode in ("foldback","combined","strong","early"):
        q.foldback = Foldback(5/3 if mode in ("strong","early") else 2)
    lab.command(dict(op="signal", enabled=True, ptt=True, ant=1, port=1,
                     khz=7025, watts=15, r=z.real, x=z.imag))
    assert r.delta == 18000
    rows = []
    with r.cores(False):
        for tick in range(1,120001):
            r.step()
            state = m.c.get(m.rf["state"]) & 255
            if not (m.c.get(m.rf["enable"]) & 255 and state < 9):
                if rows:
                    break
                continue
            if not rows and not q.forward:
                continue
            digits = bytes(m.lcd[3510:3514])
            if not rows or digits != prev:
                lcd = m.screen()[7][30:34]
                prev = digits
            rows.append((tick/2,*q.lc,round(swr(q.z),5),round(q.forward,4),
                         *m.adc[:2],m.c.get(m.rf["fast_swr"])&65535,
                         m.c.get(0x344)&65535,lcd))
        else:
            raise RuntimeError(task)
    if seed == 1:
        with (folder/f"{mode}.csv").open("w",newline="") as f:
            w = csv.writer(f,lineterminator="\n")
            w.writerow("ms L C side SWR W AN0 AN1 fast100 meter100 LCD".split())
            w.writerows(row for i,row in enumerate(rows) if i==0 or row[1:]!=rows[i-1][1:])
    meter = [row[-2] for row in rows]
    return dict(mode=mode,seed=seed,state=state,ms=len(rows)/2,
                min_W=min(row[5] for row in rows if row[5]),
                contacts=changes([row[1:4] for row in rows]),
                updates=changes(meter),
                hold_ms=max(sum(1 for _ in g) for _,g in groupby(meter))/2,
                meter_min=min(meter)/100,meter_max=max(meter)/100,
                best_held=min(g[0][4] for g in (list(seq) for _,seq in
                    groupby(rows,key=lambda x:x[1:4])) if len(g)>=40 and g[-1][5]),
                final=rows[-1][4],L=rows[-1][1],C=rows[-1][2],side=rows[-1][3])


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True,exist_ok=True)
    modes = "baseline response foldback early noise detector combined strong adc ripple".split()
    tasks = [(m,s,folder) for s in range(1,6) for m in modes if s==1 or m in modes[4:]]
    with ProcessPoolExecutor(6) as pool, (folder/"results.csv").open("w",newline="") as f:
        for i,row in enumerate(pool.map(trial,tasks)):
            if i==0:
                w = csv.DictWriter(f,row.keys(),lineterminator="\n")
                w.writeheader()
            w.writerow(row)
            f.flush()
            print(row,flush=True)

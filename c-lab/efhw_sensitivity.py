"""Sensitivity checks for the dynamic matrix. Use a separate output directory."""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from efhw_bench import BANDS, FIELDS, ROOT, SWEEP, Sweep, jobs, stock_start, stock, replacement
from plant import swr


def repeat(task):
    mode, seed, i, path, dest = task
    sweep = Sweep(SWEEP)
    saved = stock_start(next(jobs(path))) if mode != "cpu1" else None
    freqs = {**BANDS, 7025:2} if i==7 else {3600:1,50100:9,18100:5}
    with (dest/f"{mode}-{i}-{seed}.csv").open("w", newline="") as out:
        w=csv.writer(out,lineterminator="\n")
        w.writerow([*FIELDS,"seed","min_power","last_AN0","last_W"])
        for f, band in freqs.items():
            z=sweep.impedance(f)
            levels=[]
            def capture(r,ms,state,network):
                if r.plant.forward:
                    levels.append((round(r.plant.forward,4),r.m.adc[0]))
            if saved:
                result=stock(saved,band,f,z,web_bridge=True,response=mode,
                             response_seed=seed,trace=capture)
            else:
                result=replacement(i,f,z,graphics=True,stock_bridge="cpu1",response_seed=seed)
            extra=[min(levels)[0],levels[-1][1],levels[-1][0]] if levels else [""]*3
            w.writerow([i,path.name,mode,f,round(z.real,5),round(z.imag,5),round(swr(z),4),
                        *result,seed,*extra])
            out.flush()
    return mode,seed,i


if __name__=="__main__":
    folder=Path(sys.argv[1])
    folder.mkdir(parents=True,exist_ok=True)
    names={7:"08_06_26_A_V3.pk2",35:"29_04_25_A_T.pk4",36:"29_07_25_A_V3.pk3"}
    files={p.name:p for p in (ROOT/"firmware").rglob("*.pk?")}
    tasks=[(mode,1,i,files[name],folder) for i,name in names.items() for mode in ("combined","detector")]
    tasks.extend((mode,seed,7,files[names[7]],folder) for seed in range(2,6)
                 for mode in ("combined","cpu1"))
    with ProcessPoolExecutor(int(sys.argv[2])) as pool:
        for result in pool.map(repeat,tasks):
            print(result,flush=True)

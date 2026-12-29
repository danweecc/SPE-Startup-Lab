"""Isolate UART pacing, traffic and browser overhead without changing production timing."""
from web_atu_stress import run,ROOT
from web_atu_panel import trial
import csv,time,cProfile,pstats

if __name__=="__main__":
    name="08_06_26_A_V3.pk2"
    rows=[]
    for timed,traffic in ((False,False),(False,True),(True,False),(True,True)):
        r=run(name,6,timed=timed,traffic=traffic)
        assert not any(r[k] for k in ("unsafe","bad","cat_miss","overlap","saturated","watchdog")),r
        rows.append([timed,traffic,False,r["speed"],r["p95_ms"],r["frames"],r["pulses"]])
        print(rows[-1],flush=True)
    path=ROOT/"evidence/web-panel-profile.csv"
    trial(6,path)
    with path.open() as src:
        r=next(csv.DictReader(src))
        rows.append([True,True,True,*[r[k] for k in ("speed","p95_ms","frames","pulses")]])
    with (ROOT/"evidence/web-uart-profile.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow("timed traffic panel speed p95_ms frames pulses".split())
        w.writerows(rows)
    with cProfile.Profile() as profile:
        run(name,3)
    with (ROOT/"evidence/web-uart-cost.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow("file line call count self_s inclusive_s".split())
        for (file,line,call),(_,n,t,c,_) in sorted(pstats.Stats(profile).stats.items(),key=lambda item:-item[1][2])[:35]:
            w.writerow([file.replace(chr(92),"/").split("/")[-1],line,call,n,round(t,5),round(c,5)])

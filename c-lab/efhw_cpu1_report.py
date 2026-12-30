"""Check raw-input CPU1 against the earlier host conversion and fresh stock runs."""
from pathlib import Path
from collections import Counter
import sys

from efhw_bridge_report import BANDS, ROOT, dashboard, measured, read, summarize, write
from auto_board import board
from power_pickoff import sample
from web_rf import pa_forward_gain


def report(folder, out):
    old = ROOT / "hardware/efhw-bridge"
    data = list(measured(folder, ("cpu1","cpu1text")))
    assert len(data) == 1344

    def key(r):
        return int(r["id"]), int(r["khz"]), r["engine"]

    baseline = {key(r):r for r in read(old/"runs.csv")}
    index = {key(r):r for r in data}
    assert len(index) == len(data)
    for (i,f,mode),row in index.items():
        ref = baseline[i,f,"stock" if mode=="stock" else "normalized"]
        differences = [k for k in row if k!="engine" and str(row[k])!=ref[k]]
        assert not differences, (i,f,mode,differences)
    for mode in ("stock","cpu1","cpu1text"):
        rows = [r for r in data if r["engine"]==mode]
        print(mode,len(rows),sum(r["usable"] for r in rows),
              Counter((r["outcome"],r["state"]) for r in rows))

    index.update({k:r for k,r in baseline.items() if k[2] not in ("stock","auto")})
    for r in read(ROOT/"hardware/efhw-6m/runs.csv"):
        if r["engine"]=="stock":
            index[int(r["id"]),int(r["khz"]),"previous"]=r

    def compare(label,ids,freqs):
        return summarize(label,"stock","cpu1",
                         [(index[i,f,"stock"],index[i,f,"cpu1"]) for i in ids for f in freqs])
    totals = [compare(f,range(37),[f]) for f in sorted(BANDS)]
    totals.append(compare("all",range(37),BANDS))
    print(totals[-1])
    profiles=[]
    for i in range(37):
        b=board(i)
        f=sample(b.name,5,False)[0]
        rev=f*pa_forward_gain(b.name,False,1 if b.identity==61 else 2)//100
        profiles.append(dict(id=i,identity=b.identity,forward_ref=f,reverse_ref=rev,
                             **compare(b.name,[i],BANDS)))

    faults=read(folder/"aborts.csv")
    cases="drive ptt loss over comparator retune cancel under".split()
    assert len(faults)==296
    assert {(int(r["profile"]),r["case"]) for r in faults}=={(i,k) for i in range(37) for k in cases}
    assert all(r["changes"]=="0" and 0<float(r["off_ms"])<=40 for r in faults)
    assert all(int(r["at_release"])&8 for r in faults if r["case"] in ("under","over","comparator","loss"))

    out.mkdir(parents=True,exist_ok=True)
    write(out/"runs.csv",data)
    write(out/"summary.csv",totals)
    write(out/"profiles.csv",profiles)
    write(out/"aborts.csv",faults)
    dashboard(index,out,trace_dir=old)


if __name__=="__main__":
    report(Path(sys.argv[1]),Path(sys.argv[2]))

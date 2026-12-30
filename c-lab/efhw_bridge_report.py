"""Verify each EFHW trial against the final contact network and compare fixtures."""
import csv
import sys
import json
from collections import Counter
from pathlib import Path
from statistics import median

from efhw_bench import BANDS, ROOT, SWEEP, Sweep, stock_catalog
from efhw_report import write
from plant import network, swr


def read(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def measured(folder, engines=("shared","normalized","bundled","auto")):
    sweep = Sweep(SWEEP)
    assert len(sweep.freq) == 5001 and not sweep.invalid
    for spec in stock_catalog()[:38]:
        i = spec["id"]
        modes = ["stock"] if i == 37 else ["stock", *engines]
        for mode in modes:
            prefix = "stock-web" if mode == "stock" else mode
            rows = read(folder / f"{prefix}-{i:02d}.csv")
            assert len(rows) == len(BANDS) and {int(r["khz"]) for r in rows} == set(BANDS)
            for r in rows:
                assert (r["build"], int(r["id"]), r["engine"]) == (spec["name"], i, mode)
                f = int(r["khz"])
                z = sweep.impedance(f)
                assert [float(r[k]) for k in ("R","X","bare")] == [
                    round(z.real,5),round(z.imag,5),round(swr(z),4)]
                done = (r["state"],r["outcome"]) == (
                    ("9","state-exit") if mode == "stock" else ("0","saved"))
                if done:
                    lc = [int(r[k]) for k in ("L","C","side")]
                    assert abs(swr(network(f,z,*lc))-float(r["final"])) < .00006, r
                elif mode != "stock":
                    assert int(r["writes"]) == 0, r
                r["completed"] = int(done)
                r["usable"] = int(done and float(r["final"]) <= 1.5)
                yield r


def summarize(group, x, y, pairs):
    both = [(a,b) for a,b in pairs if int(a["completed"]) and int(b["completed"])]
    row = dict(group=group, left=x, right=y, pairs=len(pairs), common=len(both))
    for j, key in enumerate(("left","right")):
        for field in ("completed","usable"):
            row[key+"_"+field] = sum(int(p[j][field]) for p in pairs)
        for field in ("ms","transitions","bits","final"):
            row[key+"_"+field] = median(float(p[j][field]) for p in both) if both else ""
    row["left_lower"] = sum(float(a["final"])<float(b["final"]) for a,b in both)
    row["right_lower"] = sum(float(a["final"])>float(b["final"]) for a,b in both)
    row["same_swr"] = len(both)-row["left_lower"]-row["right_lower"]
    row["different_lc"] = sum(any(a[k]!=b[k] for k in ("L","C","side")) for a,b in both)
    return row


def dashboard(index, out, *, trace_dir=None):
    builds = {}
    for (_, f, mode), r in index.items():
        if mode == "auto":
            continue
        row = builds.setdefault(r["build"], {}).setdefault(f, {"bare":float(r["bare"])})
        if int(r["completed"]):
            info = "L {L}, C {C}, side {side}".format(**r)
            row[mode] = [float(r["final"]), float(r["ms"]), int(r["transitions"]), info]
        else:
            label = {"fault":"Protection", "state-exit":"Exit", "no-search":"No search",
                     "route-unverified":"No route"}.get(r["outcome"], r["outcome"])
            row[mode] = [None,None,None,(label+" "+r["state"]).strip()]
    template = Path(__file__).with_name("efhw_view.html").read_text(encoding="utf-8-sig")
    trace_dir = trace_dir or out
    traces={}
    for case in read(trace_dir/"lcd.csv"):
        rows=read(trace_dir/(case["load"]+"-changes.csv"))
        points=[[float(r["ms"]),float(r["network"]),int(r["mean100"])/100,float(r["LCD"])] for r in rows]
        points.append([float(case["end_ms"]),*points[-1][1:]])
        traces[case["load"]]=points
    template=template.replace("__TRACES__",json.dumps(traces,separators=(",",":")))
    (out/"index.html").write_bytes(template.replace("__DATA__",json.dumps(builds,separators=(",",":"))).encode())


def first_probe(rows):
    from auto_board import board
    from antenna_detector import stimulus
    from plant import gamma
    from power_pickoff import sample
    from web_rf import pa_forward_gain
    sweep = Sweep(SWEEP)
    for row in rows:
        if row["engine"] != "shared" or row["outcome"] != "fault":
            continue
        profile = board(int(row["id"]))
        name = profile.name
        series = 1 if profile.identity == 61 else 2
        rho = gamma(sweep.impedance(int(row["khz"])))
        f = sample(name,5,False)[0]
        gain = pa_forward_gain(name,False,series)
        rev = round((f*gain//100)*rho)
        a,b = stimulus(profile.detector,series,False,f,rho,f)
        ordinary = 3*rev>f or 3*b>a
        yield dict(build=name,khz=row["khz"],AN0=f,AN1=rev,AN2=a,AN3=b,gain=gain,
                   predicted=1032 if ordinary else 520,observed=int(row["state"]),
                   ms=row["ms"],writes=row["writes"],transitions=row["transitions"])


def report(folder, out):
    data = list(measured(folder))
    assert len(data) == 2232
    base = read(ROOT / "hardware/efhw-6m/runs.csv")
    key = lambda r: (int(r["id"]), int(r["khz"]), r["engine"])
    index = {key(r):r for r in data}
    assert len(index)==len(data)
    for row in base:
        i,f,m = key(row)
        if m=="stock":
            index[i,f,"previous"]=row
        else:
            assert all(str(index[i,f,m][k])==v for k,v in row.items()), row
    totals = []
    for mode in ("stock","shared","normalized","bundled","auto"):
        batch = [r for r in data if r["engine"]==mode]
        print(mode,len(batch),sum(r["usable"] for r in batch),
              Counter((r["outcome"],r["state"]) for r in batch))
    for x,y,n in [("previous","stock",38),("stock","shared",37),
                  ("stock","normalized",37),("stock","bundled",37),("bundled","normalized",37)]:
        for freq in [*sorted(BANDS),None]:
            pairs = [(index[i,f,x],index[i,f,y]) for i in range(n) for f in BANDS
                     if freq is None or f==freq]
            totals.append(summarize(freq or "all",x,y,pairs))
    out.mkdir(parents=True,exist_ok=True)
    probes = list(first_probe(data))
    assert len(probes)==443
    assert all(r["predicted"]==r["observed"] and int(r["transitions"])==0 and int(r["writes"])==0 for r in probes)
    write(out/"first-probe.csv",probes)
    dashboard(index, out)
    write(out/"runs.csv",data)
    write(out/"summary.csv",totals)
    write(out/"profiles.csv",[summarize(index[i,7140,"stock"]["build"],"stock","normalized",
          [(index[i,f,"stock"],index[i,f,"normalized"]) for f in BANDS]) for i in range(37)])


if __name__=="__main__":
    report(Path(sys.argv[1]),Path(sys.argv[2]))

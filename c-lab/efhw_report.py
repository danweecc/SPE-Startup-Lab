"""Validate paired results and map nominal matching headroom across measured EFHW samples."""
import csv
import sys
from statistics import median
from pathlib import Path
import numpy as np
from efhw_bench import BANDS, SWEEP, Sweep, stock_catalog
from plant import network, swr

CAP = np.array([sum(v for j,v in enumerate((2.5,5,10,20,40,80,164,328,660,1320))
                    if i>>j & 1) for i in range(1024)]) * 1e-12
assert (np.diff(CAP)>0).all()


def optimum(f,z):
    """Lossless model only. For fixed R (or G), minimize residual X (or B)."""
    omega=2*np.pi*f*1000
    step=omega*0.05e-6
    b=omega*CAP
    # Load shunt. For each C the closest series inductance is optimal.
    za=1/(1/z+1j*b)
    l=np.rint(-za.imag/step).clip(0,127).astype(int)
    a=za+1j*l*step
    c=int(np.argmin(abs((a-50)/(a+50))))
    # Source shunt. For each L check both neighbors in the capacitor table.
    y=1/(z+1j*step*np.arange(128))
    i=np.searchsorted(b,-y.imag).clip(1,len(b)-1)
    codes=i-(abs(y.imag+b[i-1])<abs(y.imag+b[i]))
    y=y+1j*b[codes]
    j=int(np.argmin(abs((1-50*y)/(1+50*y))))
    return min((swr(network(f,z,*p)),*p) for p in [(int(l[c]),c,1),(j,int(codes[j]),0)])


def write(path,rows):
    with path.open("w",newline="") as dst:
        w=csv.DictWriter(dst,list(rows[0]),lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def compare(folder,out):
    out.mkdir(parents=True,exist_ok=True)
    s=Sweep(SWEEP)
    assert len(s.freq)==5001 and not s.invalid
    curve=[]
    for f in s.freq:
        z=s.impedance(f)
        best,l,c,h=optimum(f,z)
        curve.append(dict(khz=round(f,1),R=round(z.real,5),X=round(z.imag,5),bare=round(swr(z),5),
                          ideal=round(best,5),L=l,C=c,side=h))
    write(out/"curve.csv",curve)
    raw=[]
    data={}
    for spec in stock_catalog()[:38]:
        i=spec["id"]
        for mode in (["stock"] if i==37 else ["stock","auto","bundled"]):
            with (folder/f"{mode}-{i:02d}.csv").open() as src:
                rows=list(csv.DictReader(src))
            assert len(rows)==len(BANDS) and {int(r["khz"]) for r in rows}==set(BANDS)
            for r in rows:
                f=int(r["khz"])
                assert int(r["id"])==i and r["engine"]==mode and r["build"]==spec["name"]
                z=s.impedance(f)
                assert round(swr(z),4)==float(r["bare"])
                completed=(r["outcome"],r["state"]) in [("state-exit","9"),("saved","0")]
                if completed:
                    lc=tuple(int(r[k]) for k in ("L","C","side"))
                    assert abs(float(r["final"])-swr(network(f,z,*lc)))<.00006, r
                r["completed"]=int(completed)
                r["usable"]=int(completed and float(r["final"])<=1.5)
                raw.append(r)
                data[i,f,mode]=r
    assert len(data)==len(raw)==1344
    write(out/"runs.csv",raw)
    pairs=[]
    for i in range(37):
        for f in sorted(BANDS):
            a,b,d=(data[i,f,m] for m in ("stock","bundled","auto"))
            pairs.append((a,b,d))
    summary=[]
    for freq in [*sorted(BANDS),None]:
        batch=[t for t in pairs if freq is None or int(t[0]["khz"])==freq]
        both=[(a,b) for a,b,d in batch if a["completed"] and b["completed"]]
        row=dict(khz=freq or "all",pairs=len(batch),common=len(both))
        for j,k in enumerate(("stock","bundled","auto")):
            for field in ("completed","usable"):
                row[k+"_"+field]=sum(t[j][field] for t in batch)
        for j,k in enumerate(("stock","bundled")):
            for field in ("ms","transitions","bits","final"):
                row[k+"_"+field]=round(median(float(t[j][field]) for t in both),6) if both else ""
        row["differences"]=sum(any(b[k]!=d[k] for k in ("outcome","state","L","C","side","final","transitions","ms")) for a,b,d in batch)
        summary.append(row)
    write(out/"summary.csv",summary)
    print(summary[-1])


if __name__=="__main__":
    compare(Path(sys.argv[1]),Path(sys.argv[2]))

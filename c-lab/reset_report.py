"""Summarise the strict audit without redistributing binaries or large raw traces."""
import csv
from collections import Counter, defaultdict
from pathlib import Path
import sys
from audit_report import report
from dependency_audit import sites


def reduce(source, dest):
    report(source, dest)
    # Retain reset values, phase-end samples, mode and I/O groups. The full
    # register trace can be regenerated locally with audit_report.py.
    with (dest/"registers.csv").open(newline="") as f:
        rows=list(csv.DictReader(f))
    counts=Counter()
    ends=defaultdict(dict)
    modes=defaultdict(set)
    for row in rows:
        name,cpu,kind,key,seen,s,c=row.values()
        if kind=="end":
            pin, value=key.split()
            for side, stages in enumerate((s,c)):
                for stage in stages.split():
                    ends[name,cpu,stage,pin][side]=value
        elif kind=="mode":
            modes[name].add(key)
        elif kind in ("bank","setup","adc","spi1","port_read"):
            counts[cpu,kind,key,seen]+=1
    assert len(modes)==37 and all({"STANDBY","OPERATE","TX","FAULT"}<=v for v in modes.values())
    assert len(ends)==37*6*14 and all(len(v)==2 for v in ends.values())
    def save(name, header, data):
        with (dest/name).open("w", newline="") as f:
            w=csv.writer(f,lineterminator="\n")
            w.writerow(header.split())
            w.writerows(data)
    save("resources.csv","cpu type value seen builds",([*k,v] for k,v in sorted(counts.items())))
    save("signals.csv","build cpu stage signal stock replacement",([*k,v[0],v[1]] for k,v in sorted(ends.items())))
    save("sources.csv","cpu file line column direction index",
         [r for r in sites() if r[0]=="1"]+sites(strict=True))
    with (dest/"sources.csv").open(newline="") as f:
        print(Counter((r["cpu"],r["direction"]) for r in csv.DictReader(f)))
    print(Counter((k[1],k[-1],v[0]==v[1]) for k,v in ends.items()))


if __name__=="__main__":
    reduce(Path(sys.argv[1]),Path(sys.argv[2]))

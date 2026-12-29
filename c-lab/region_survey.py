"""Regional evidence audit. Avoid assigning regions from unlabelled samples."""
import re
from stock_an4 import ROOT,csv,read
from core_matrix import jobs
from collections import defaultdict

def survey():
    commands=defaultdict(lambda:defaultdict(set))
    for f in ("stock-an4","stock-an4-low"):
        for r in read("../evidence/"+f):
            if r["case"]=="adc" and r["operate"]=="1" and r["adc"]=="0":
                commands[r["name"]][r["identity"]].add((r["level"],r["p0"]))
    ports=read("port-study/port-sites")
    for _,name,m,p in jobs(ROOT/"firmware"):
        labels=[]
        for cpu,data in (("M",m),("P",p)):
            for match in re.finditer(rb"[ -~]{4,}",data):
                if re.search(rb"(?i)\b(FCC|EU|U[.]?S[.]?A|EUROPE|ATTENUATOR|REGION)\b",match[0]):
                    labels.append(cpu+":"+hex(match.start())+" "+match[0].decode()[:50])
        groups=commands[name]
        pins=[sorted(set(r["extracted_bits"] for r in ports if r["build"]==name and r["cpu"]==c)) for c in ("M","P")]
        yield [name,len(groups),len(set(map(frozenset,groups.values()))),
               "; ".join(x+"="+" ".join(a+":"+b for a,b in sorted(y)) for x,y in groups.items()),
               " | ".join(labels),*[" ".join(p) for p in pins]]

if __name__=="__main__":
    with (ROOT/"evidence/regional-evidence.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow("build identities p0_patterns level_p0 ascii_candidates cpu1_inputs cpu2_inputs".split())
        w.writerows(survey())

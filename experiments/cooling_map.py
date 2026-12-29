"""Join CPU2 comparison sites to measured command changes in the stock traces."""
import csv
from hashlib import sha256
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"simulator"))
from core_matrix import jobs
from feedback import fan_source
from fw import dis


def read(file):
    with (ROOT/"evidence"/file).open(encoding="utf-8-sig") as stream:
        return list(csv.DictReader(stream))


def index(job, hold, ramp):
    _, name, _, image = job
    z = dis(image)
    source = fan_source(z, sha256(image).hexdigest())
    control = " ".join(map(hex,source)) if isinstance(source,tuple) else source
    stores = [hex(k) for k,v in z.items() if v.startswith("sw ") and
              ("0x3020(" in v or "0x3220(" in v)]
    comparisons = [(k,int(v.split()[-1],0)) for k,v in z.items()
                   if v.startswith("slti") and 30<=int(v.split()[-1],0)<=100]
    ladders=[]
    pairs=[]
    for j,(pc,t) in enumerate(comparisons):
        window=comparisons[j:j+13]
        if [x for _,x in window]==[75,73,70,67,64,61,58,55,52,49,46,43,40] and window[-1][0]-pc<320:
            ladders.append(hex(pc))
        if t==42 and (j+1<len(comparisons) and comparisons[j+1][1]==39 and comparisons[j+1][0]-pc<=48):
            pairs.append(hex(pc))
    row=dict(build=name,control=control,pwm_stores=" ".join(stores),
             comparison_ladders=" ".join(ladders),compare_42_39=" ".join(pairs))
    def state(sample):
        return sample["demandA"]+"/"+sample["demandB"]
    for direction in ["warm","cool","hot"]:
        for item in hold:
            if item["build"]==name and item["direction"]==direction:
                row[direction+str(int(float(item["temp"])))]=state(item)
    for direction in ["up","down"]:
        data=[r for r in ramp if r["build"]==name and r["direction"]==direction]
        assert data and stores
        row[direction+"_steps"]=" ".join(str(int(float(r["temp"])))+"="+state(r)
            for i,r in enumerate(data) if not i or state(r)!=state(data[i-1]))
    return row


if __name__=="__main__":
    hold=read("carrier-hold.csv")
    ramp=read("carrier-ramp.csv")
    rows=[index(job,hold,ramp) for job in jobs(ROOT/"firmware")]
    assert len(rows)==37
    with (ROOT/"evidence/cooling-map.csv").open("w",newline="") as stream:
        writer=csv.DictWriter(stream,dict.fromkeys(k for row in rows for k in row))
        writer.writeheader()
        writer.writerows(rows)

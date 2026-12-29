"""Verify ADC sweeps and inventory GP-relative AN4 readers."""
from stock_an4 import ROOT,sites,read,tasks,csv
from collections import Counter,defaultdict
from core_matrix import jobs

def report(job):
    z,gp,peak,mean=sites(job)
    def readers(slot):
        return sorted(k for k,v in z.items() if v.startswith(("lhu ","lh ")) and v.endswith(slot))
    def ram(slot):
        return hex(gp+int(slot.split("(")[0],0))
    def offsets(keys):
        return " ".join(map(hex,keys))
    load,=readers(mean)
    reg=z[load].split()[1].strip(',')
    add=next(k for k in range(load+4,load+52,4) if z[k].startswith('addu ') and reg in z[k].replace(',','').split()[2:])
    store=next(k for k in range(add+4,add+64,4) if z[k].startswith("sw "+z[add].split()[1]+" "))
    accum=z[store].split()[-1]
    accesses=sorted(k for k,v in z.items() if v.endswith(accum) and v.startswith("lw "))
    return [job[1],ram(mean),hex(load),hex(add),hex(store),ram(accum),offsets(accesses),ram(peak),offsets(readers(peak))]
if __name__=="__main__":
    records=[report(j) for j in jobs(ROOT/"firmware")]
    print(Counter((len(r[6].split()),bool(r[-1])) for r in records))
    with (ROOT/"evidence/stock-an4-sites.csv").open("w",newline="") as f:
        w=csv.writer(f)
        w.writerow("file mean_ram mean_load add store sum_ram sum_loads peak_ram peak_loads".split())
        w.writerows(records)
    groups=defaultdict(list)
    for file in ("stock-an4","stock-an4-low"):
        for r in read("../evidence/"+file):
            assert r["adc"]==r["peak"]==r["mean"]
            groups[r["name"],int(r["identity"]),int(r["step"])].append(r)
    valid=set()
    for (name,identity,k),rows in groups.items():
        assert [int(r["adc"]) for r in rows]==[0,200,400,600,800,1023,0]
        if (name,identity)==("28_03_25_A_T.pk4",62):
            assert all(r["operate"]=="0" for r in rows)
            continue
        assert all((r["ra14"],r["operate"],r["rf1"],r["fault"])==("1","1","0","0") for r in rows[:-1])
        assert (rows[-1]["ra14"],rows[-1]["operate"],rows[-1]["rf1"])==("0","0","1")
        valid.add((name,identity,int(rows[0]["level"])))
    expected={(job[1],identity,level) for job,identity in tasks(ROOT/"firmware") if (job[1],identity)!=("28_03_25_A_T.pk4",62) for level in range(2 if job[1].endswith("pk5") else 3)}
    assert valid==expected,(expected-valid,valid-expected)
    print(len(groups),len(valid),Counter(n[-1] for n,i,l in valid),Counter(l for n,i,l in valid))

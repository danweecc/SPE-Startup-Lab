"""Schematic-only transfer and harmonic rejection. No RF is generated."""
from filter_2k import scattering
from math import log10
from destination_evidence import rows, OUT, csv

def calculate():
    for x in rows("filter-direct"):
        if not x["build"].endswith(".pk1") or x["band"]!=x["index"]:continue
        f=int(x["khz"])
        code=int(x["filter"])
        loss=[]
        for harmonic in range(1,6):
            r,t=scattering(code,f*harmonic)
            assert abs(abs(r)**2+abs(t)**2-1)<1e-10
            loss.append(-20*log10(max(abs(t),1e-30)))
        yield [x["build"],code,f,*[round(y,3) for y in loss],
               *[round(y-loss[0],3) for y in loss[1:]]]

if __name__=="__main__":
    with (OUT/"filter-harmonics.csv").open("w",newline="") as fp:
        w=csv.writer(fp,lineterminator="\n")
        w.writerow("build code khz loss1 loss2 loss3 loss4 loss5 relative2 relative3 relative4 relative5".split())
        w.writerows(calculate())

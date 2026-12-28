"""Only synthetic disposable EEPROMs. Reboot from byte copies at write boundaries."""
from autonomous import Pair,catalog
from serial_config import Link,Local,b
from concurrent.futures import ProcessPoolExecutor
import csv,sys

def trial(i):
    r=Pair(i,journal=True)
    r.advance(320)
    link=Link(Local(r))
    raw=link.read()
    assert raw==link.pack(r.base)
    changed=bytearray(raw)
    j=next(j for j,(a,mask) in enumerate(b.masks(i)) if a==1 and mask&2)
    changed[j]^=2
    changed[link.fields:link.fields+3]=bytes([3,4,1])
    cuts={}
    orig=r.m.storage.service
    def capture(c):
        pending=c.storage.pending
        orig(c)
        if pending and not c.storage.pending:
            _,a,data=pending
            if a==0xc040 and data!=bytes([255])*64:
                cuts["armed"]=bytes(c.ee)
            elif a<0xc000 or a>=0xe900:
                cuts["target"]=bytes(c.ee)
    r.m.storage.service=capture
    link.upload(changed)
    r.m.storage.service=orig
    assert link.pack(r.m.ee)==changed and set(cuts)=={"armed","target"}
    r.advance(160)
    link.upload(raw)
    r.advance(160)
    def protected(image):
        return image[:0xc000]+image[0xe900:]
    assert protected(bytes(r.m.ee))==protected(r.base)
    assert r.get(132)==2 and not r.m.report()["fault"]
    for image in cuts.values():
        x=Pair(i,journal=True,restart=image)
        x.advance(350)
        assert x.get(139)==2 and not x.m.report()["fault"],(i,x.m.report(),x.get(139))
        assert protected(bytes(x.m.ee))==protected(r.base)
    return [i,catalog()[i]["name"],link.fields,len(raw)-link.fields,r.get(132),len(cuts),r.m.eeops["pages"]]

if __name__=="__main__":
    with ProcessPoolExecutor(9) as pool,open(sys.argv[1],"w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("profile build settings atu_bytes commits cut_recoveries programs".split())
        for row in pool.map(trial,range(37)):
            w.writerow(row)
            print(*row,flush=True)

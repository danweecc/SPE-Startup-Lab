"""Only synthetic disposable EEPROMs. Reboot from byte copies at write boundaries."""
from autonomous import Pair,catalog
from serial_config import Link,Local,b
from concurrent.futures import ProcessPoolExecutor
import csv,sys

def trial(i,audit=False):
    r=Pair(i,journal=True)
    if audit:r.m.storage.ticks_per_bit=96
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
        if audit:x.m.storage.ticks_per_bit=96
        x.advance(350)
        assert x.get(139)==2 and not x.m.report()["fault"],(i,x.m.report(),x.get(139))
        assert protected(bytes(x.m.ee))==protected(r.base)
    extra=[]
    if audit:
        settings={a for a,mask in b.masks(i)}
        atu={a+j for a in b.routes(link.slots) for j in range(3)}
        pages={a&~63 for a in settings|atu}
        assert not settings&atu and min(pages)>=0 and max(pages)<0x20000
        assert not any(0xc000<=p<0xe900 for p in pages)
        assert len(pages)<=128
        last=0xc080+64*len(pages)
        writes={int(a,16) for _,a,_,_ in r.m.changes}
        assert all(0xc000<=a<last or (a&~63) in pages for a in writes)
        # A logical restore does not reconstruct the previous scratch bytes.
        image=bytes(r.m.ee)
        prior=r.base
        assert len(image)==len(prior)
        residual=sum(a!=b for a,b in zip(image,prior))
        # Exercise the actual durable snapshot path, including the journal,
        # opaque bytes and spare bank, in a disposable workspace.
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from types import SimpleNamespace
        from auto_snapshot import Workspace, export, restore
        name=catalog()[i]["name"]
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            src=Workspace(root,i,name)
            src.checkpoint(SimpleNamespace(ee=prior,changes=[]))
            digest=export(root,i,root/"before.bin")
            src.checkpoint(r.m)
            restored=restore(root/"before.bin",root/"rollback")
            assert restored==digest and Workspace(root/"rollback",i,name).image==prior
            assert Workspace(root,i,name).image==image
        extra=[len(pages),last-0xc000,hex(last-1),residual,1]
    return [i,catalog()[i]["name"],link.fields,len(raw)-link.fields,r.get(132),len(cuts),r.m.eeops["pages"]]+extra

if __name__=="__main__":
    audit="--audit" in sys.argv
    with ProcessPoolExecutor(5 if audit else 9) as pool,open(sys.argv[1],"w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("profile build settings atu_bytes commits cut_recoveries programs".split()+("pages max_journal_bytes last_address residual_bytes snapshot_match".split() if audit else []))
        for row in pool.map(trial,range(37),[audit]*37):
            w.writerow(row)
            print(*row,flush=True)

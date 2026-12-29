"""Matched web AUTO run. Build AUTO and fast_blocks.py before running."""
import os,sys,time
from pathlib import Path
from unittest.mock import patch
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from web_lab import Lab,catalog

def run(name,mode):
    lab=Lab()
    with patch.dict(os.environ,SPE_AUTO_IO=mode),patch("secrets.randbelow",side_effect=[123,456]):
        for i,v in enumerate(("1graphic","2auto"),1):
            lab.handle(dict(op="stage",side=i,variant=v),None,0,"")
        lab.handle(dict(op="program",profile=name),None,0,"")
    lab.running=False
    r=lab.r
    assert r.m.auto_native==r.p.auto_native==(mode=="native")
    state=[]
    def record():
        s=lab.snapshot()
        state.append({k:s[k] for k in ("ms","lcd","lines","operating","audio","tuning","adc","network","words","ptt","watts","writes")})
        for c in (r.m,r.p):
            state.append((bytes(c.u.mem_read(0,65536)),bytes(c.u.mem_read(0x1f800000,0x100000)),
                          dict(c.cp),dict(c.irqs),dict(c.lines),dict(c.scan_log),bytes(c.ee),
                          tuple(bytes(ch) for ch in c.tx),tuple(c.dispatch.trace)))
    lab.advance(600)
    record()
    start=time.perf_counter()
    lab.advance(500)
    speed=.5/(time.perf_counter()-start)
    record()
    for key in [17,16,12,9]:
        lab.command(dict(op="key",key=key))
        lab.advance(100)
        record()
    lab.command(dict(op="signal",khz=7140,watts=5,gain=12,port=1,ant=1,r=50,x=0,enabled=True,ptt=True))
    lab.advance(80)
    record()
    lab.command(dict(op="fault",name="Drive trip",on=True))
    lab.advance(30)
    record()
    lab.command(dict(op="release"))
    lab.advance(50)
    record()
    return speed,state

def check(name):
    slow,a=run(name,"python")
    fast,b=run(name,"native")
    for i,(x,y) in enumerate(zip(a,b,strict=True)):
        if x!=y:
            if isinstance(x,tuple):
                print("different",name,i,[j for j,(u,v) in enumerate(zip(x,y)) if u!=v])
            raise AssertionError((name,i))
    return name,round(slow,3),round(fast,3)

if __name__=="__main__":
    names=[r["name"] for r in catalog()] if "--all" in sys.argv else ["08_06_26_A_V3.pk2"]
    with ProcessPoolExecutor(5 if len(names)>1 else 1) as pool:
        for row in pool.map(check,names):print(*row,flush=True)

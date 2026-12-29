"""Replay the 5 W ANT1 mismatch using the distributed AUTO pair."""
from concurrent.futures import ProcessPoolExecutor
from web_bundle import Lab, catalog, BUNDLED

def check(name):
    lab=Lab()
    def send(op,**data):
        return lab.handle(dict(op=op,**data),None,0,"")
    send("experimental",profile=name)
    send("restart")
    r=lab.r
    lab.advance(900)
    assert r.g.get(110)==1,name
    r.press(13)
    lab.advance(1200)
    assert r.g.get(110)==2,name
    def tx(khz,resistance):
        send("signal",khz=khz,watts=5,port=1,ant=1,r=resistance,x=0,enabled=True,ptt=True,sequence=True)
        lab.advance(550)
        v=lab.snapshot()["operating"]
        assert v["mode"]==3 and v["watts"]>5 and not v["faults"],(name,v)
        assert v["frequency"]==khz*1000,(name,v)
        return v
    v=tx(14200,50)
    assert v["swrAnt"]==100 and v["page"]==0,(name,v)
    r.press(12)
    lab.advance(100)
    assert lab.snapshot()["operating"]["page"]==1,name
    send("release")
    lab.advance(1800)
    v=tx(14200,85)
    assert 165<=v["swrAnt"]<=175,(name,v)
    send("release")
    lab.advance(1800)
    send("signal",sequence=True,khz=7140,watts=5,port=1,ant=1,r=30,x=30,enabled=True,ptt=True)
    lab.advance(950)
    def display():
        r.press(12)
        lab.advance(100)
    display()
    assert r.m.report()["fault"]==0x408 and r.g.get(110)==6,name
    s=lab.snapshot()
    assert s["operating"]["swrAnt"]>200 and s["operating"]["watts"],(name,s["operating"])
    assert sum(e[2]==1600 for e in s["audio"]["events"])>=2,name
    send("release")
    display()
    assert r.g.get(110)==6,name
    lab.advance(1900)
    # No second key required after detector decay.
    assert not r.m.report()["fault"] and r.g.get(110)==1 and not r.g.get(960),name
    assert not r.ptt and not r.plant.drive.enabled and r.m.lines[5]&2,name
    return name

if __name__=="__main__":
    with ProcessPoolExecutor(5) as pool:
        results=list(pool.map(check,[item["name"] for item in catalog()]))
    print(len(results),"AUTO profiles passed",BUNDLED)

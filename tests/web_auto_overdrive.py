"""Exercise replacement drive sensing via signal generator on all hardware profiles."""
from concurrent.futures import ProcessPoolExecutor
from web_atu_stress import create,catalog

def check(name):
    lab=create(name,False)
    r=lab.r
    def key(w):
        lab.command(dict(op="signal",khz=14050,watts=w,port=1,ant=1,r=50,x=0,enabled=True,ptt=True))
    lab.advance(800)
    assert r.g.get(110)==1,name
    key(95)
    lab.advance(50)
    assert not lab.drive_seen and not r.g.get(115),name
    lab.command(dict(op="release"))
    # Wait for the 220 ms input peak detector to decay after standby RF.
    lab.advance(1650)
    assert r.m.adc[4]==0,name
    r.press(13)
    lab.advance(1200)
    assert r.g.get(960),name
    key(1)
    lab.advance(50)
    assert not lab.drive_seen,name
    key(95)
    lab.advance(30)
    assert lab.drive_seen and r.g.get(110)==6 and r.g.get(115)&1 and not r.g.get(960),name
    # After a trip the operator must release and restart in standby.
    lab.command(dict(op="release"))
    lab.advance(30)
    assert r.g.get(110)==6 and not r.g.get(960)
    lab.command(dict(op="restart"))
    r=lab.r
    lab.advance(800)
    assert r.g.get(110)==1 and not r.g.get(115)
    def pulse(ms):
        r.board.faults.add("Drive trip")
        lab.advance(ms)
        r.board.faults.clear()
        lab.advance(30)
        return lab.snapshot()["protection"]["events"][-1]
    one=pulse(10)
    assert one["severity"]=="transient" and not one["repeated"] and not r.g.get(115),name
    two=pulse(10)
    assert two["repeated"] and r.g.get(115)&1,name
    lab.advance(1050)
    three=pulse(130)
    assert three["severity"]=="persistent" and not three["repeated"],name
    return name

if __name__=="__main__":
    with ProcessPoolExecutor(5) as pool:
        results=list(pool.map(check,[row["name"] for row in catalog()]))
        assert len(results)==37
        print(len(results),"AUTO profiles passed")

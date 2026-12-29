"""Compare AUTO cooldown and stock board resume on local profiles."""
from concurrent.futures import ProcessPoolExecutor
import os
from tempfile import TemporaryDirectory
from web_standby import Lab, ROOT, local_packages
import rig_state

def cooling(name, stall):
    lab=Lab()
    lab.command(dict(op="experimental",profile=name))
    lab.command(dict(op="restart"))
    lab.running=False
    r=lab.r
    r.cooler.stall=stall
    r.plant.temp=50
    lab.advance(1500)
    assert r.m.adc[5]==r.p.adc[0]==round(r.plant.temp/.322)
    assert not r.g.tach_mask
    assert r.plant.cooling==sum(r.cooler.rpm)/12000
    return r.plant.temp,sum(r.cooler.edges),[round(v) for v in r.cooler.rpm]

def signature(lab):
    r=lab.r
    return (r.time,bytes(r.m.ee),lab.snapshot()['lcd'],r.plant.fans.rpm.copy(),
            *[c.u.reg_read(rig_state.REGS[0]) for c in (r.m,r.p)])

def check(path):
    raw=path.read_bytes()
    with TemporaryDirectory() as directory:
        os.environ["SPE_STATE_DIR"]=directory
        a=Lab()
        a.install(raw,path.name)
        a.running=False
        a.advance(800)
        a.r.setptt(1)
        try:a.command(dict(op="saveState"))
        except ValueError as e:assert 'PTT' in str(e)
        else:raise AssertionError("Saved keyed board")
        a.r.setptt(0)
        a.command(dict(op="saveState"))
        b=Lab()
        b.install(raw,path.name,off=True)
        b.command(dict(op="loadState"))
        assert not b.running and signature(a)==signature(b),path.name
        a.advance(200)
        b.advance(200)
        assert signature(a)==signature(b),path.name
    running=cooling(path.name,0)
    stopped=cooling(path.name,15)
    assert stopped[1]==0 and running[1]>0 and running[0]<stopped[0],(path.name,running,stopped)
    return path.name,running,stopped

if __name__=="__main__":
    with ProcessPoolExecutor(5) as pool:
        results=list(pool.map(check,local_packages(ROOT/"firmware").values()))
    print(len(results),"profiles passed")
    for row in results:
        if row[0].startswith("08_06_26"):print(row)

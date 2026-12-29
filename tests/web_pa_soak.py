"""Simulated continuous drive. No connection to an amplifier."""
from web_carrier import boot,main,key,signal,sample,screen
from web_atu_stress import create


def test(path,mode):
    if mode in ("plateau","equilibrium"):
        lab=boot(path)
        r=lab.r
        for _ in range(3):
            if r.board.power_index==1:break
            key(lab,11)
        key(lab,13)
        lab.advance(1200)
        assert r.board.power_index==1
        signal(lab,15)
        rows=[]
        for t in range(1,361 if mode=="equilibrium" else 151):
            lab.advance(1000)
            rows.append(dict(build=path.name,**sample(lab,t*1000),lcd=screen(r.m)))
        lab.command(dict(op="release"))
        return rows
    assert mode=="soak"
    lab=create(path.name,False)
    r=lab.r
    g=r.g
    lab.advance(1000)
    for _ in range(3):
        if g.get(118)==(1 if g.family==5 else 2):break
        key(lab,11)
    key(lab,13)
    lab.advance(1200)
    lab.command(dict(op="thermal",variable=True,two=True,ambient=23,airflow=1))
    q=r.plant
    drive=2 if g.family==2 else 12
    lab.command(dict(op="signal",khz=7140,watts=drive,port=1,ant=1,r=50,x=0,
                     enabled=True,ptt=True,sequence=True))
    rows=[]
    for t in range(1,76):
        lab.advance(1000)
        rows.append(dict(build=path.name,seconds=t,drive=drive if t<=60 else 0,
                         mode=g.get(110),level=g.get(118),watts=round(q.forward,1),
                         current=round(r.board.amps,2),adc=r.p.adc[2],
                         sink=round(q.temp,2),junction=round(q.junction,2),
                         rpmA=round(r.cooler.rpm[0]),rpmB=round(r.cooler.rpm[2]),
                         cpu1=r.m.report()["fault"],cpu2=r.p.report()["fault"]))
        if t==60:lab.command(dict(op="release"))
    assert rows[0]["watts"]>drive and not rows[-1]["watts"],rows[0]
    assert not any(row["cpu1"] or row["cpu2"] for row in rows)
    assert rows[59]["mode"]==(3 if g.family==5 else 7)
    assert rows[-1]["mode"]==2 and rows[-1]["level"]==1
    return rows


if __name__=="__main__":
    main(test)

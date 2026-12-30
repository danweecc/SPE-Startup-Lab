"""Stock-free AUTO guest feedback under controlled virtual drive."""
from web_atu_stress import create
from web_carrier import main,key


def trial(path,mode):
    if mode=="baseline":
        from web_carrier import Lab
        import web_builds
        web_builds.SNAPSHOT=web_builds.BASE.parent/'bundled'/'v0_21_3'
        lab=Lab()
        lab.command(dict(op="experimental",profile=path.name))
        lab.handle(dict(op="restart"),None,0,"")
        lab.running=False
    else:
        assert mode=="feedback"
        lab=create(path.name,False)
    r=lab.r
    g=r.g
    lab.advance(1000)
    for _ in range(3):
        if g.get(118)==(1 if g.family==5 else 2): break
        key(lab,11)
    key(lab,13)
    lab.advance(1200)
    lab.command(dict(op='thermal',two=True,variable=True,ramp=False,ambient=23,airflow=1))
    nominal=r.m.pots[0]
    w={1:40,2:15,3:46,4:41,5:60}[g.family]
    rows=[]
    for stage,request in [('normal',w),('abrupt',15 if g.family==2 else 60)]:
        lab.command(dict(op='signal',khz=7140,watts=request,port=1,ant=1,r=50,x=0,
                         enabled=True,ptt=True,sequence=True,alc=stage=='normal',alcDelay=0))
        peak=0
        for t in range(100):
            lab.advance(10)
            peak=max(peak,r.p.adc[2])
            if r.m.report()['fault']:break
        rows.append(dict(build=path.name,stage=stage,request=request,nominal=nominal,
                        p0=r.m.pots[0],actual=round(r.board.front.actual,2),
                        volts=round(r.board.front.radio.volts,3),peak=peak,adc=r.p.adc[2],
                        output=round(r.plant.forward,1),cpu1=r.m.report()['fault'],
                        cpu2=r.p.report()['fault'],mode=g.get(110)))
        lab.command(dict(op='release'))
        lab.advance(1600)
        if rows[-1]['cpu1']:break
    if mode=="feedback":
        assert len(rows)==2 and rows[0]["mode"]==3 and not rows[0]["cpu1"]
        assert not rows[0]["cpu2"] and not rows[1]["cpu2"]
        assert rows[1]["cpu1"]==(2 if g.family in (1,4) else 0)
    return rows


if __name__=='__main__':main(trial)

"""Current compiled AUTO only. Exercise levels through the guest and virtual AN5."""
from web_carrier import key,main
from web_atu_stress import create
import web_state

def trial(path,mode):
    lab=create(path.name,False)
    r=lab.r
    g=r.g
    addr=web_state.locate(True,'derate_reason',4)
    def reason():return int.from_bytes(r.m.u.mem_read(addr,4),'little')
    top=1 if g.family==5 else 2
    lab.advance(1000)
    for _ in range(3):
        if g.get(118)==top:break
        key(lab,11)
    key(lab,13)
    lab.advance(1200)
    assert g.get(960)==top+1
    rows=[]
    def tx(w):
        lab.command(dict(op='signal',khz=7140,watts=w,port=1,ant=1,r=50,x=0,
                         enabled=True,ptt=True,sequence=True))
        lab.advance(500)
        assert g.get(110)==3 and g.contacts()==3 and not r.m.lines[5]&2
    def hold(cause):
        assert reason()==cause and g.get(110)==7 and r.m.lines[5]&2 and not g.get(992)
        assert g.get(988)==3 and not r.m.report()['fault']
    def release(stage,cause):
        hold(cause)
        old=g.get(118)
        assert g.contacts()==3
        lab.command(dict(op='release'))
        for delay in range(50,5501,50):
            lab.advance(50)
            if g.get(118)!=old:break
        assert g.get(118)==old-1 and g.contacts()==0 and not reason(),(stage,delay,g.get(118),g.contacts(),reason())
        lab.advance(1000)
        assert not r.m.report()['fault'] and not r.p.report()['fault'] and g.get(960)==old
        rows.append(dict(build=path.name,event=stage,old=old,new=g.get(118),release_ms=delay))
    r.plant.speed=0
    if mode=='steady':
        tx(15)
        lab.advance(1400)
        lab.command(dict(op='release'))
        lab.advance(2200)
        assert not reason() and g.get(118)==top
        tx(15)
        lab.advance(2300)
        assert not reason()
        lab.advance(700)
        release('carrier',1)
        tx(2)
    else:
        tx(2)
        if top==2:
            r.plant.temp=59
            lab.advance(200)
            assert not reason()
            r.plant.temp=61
            lab.advance(300)
            release('warm',2)
            tx(2)
        r.plant.temp=69
        lab.advance(300)
        release('hot',2)
        tx(2)
        r.plant.temp=73
        lab.advance(300)
        assert g.get(110)==6 and r.m.report()['fault'] and r.p.report()['fault'] and r.m.lines[5]&2
        assert not g.get(992)
        rows.append(dict(build=path.name,event='trip',old=0,new='fault',release_ms=''))
    return rows

if __name__=='__main__':main(trial)

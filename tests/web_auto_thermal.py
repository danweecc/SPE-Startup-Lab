"""Bundled AUTO steady carrier followed by temperature steps. Simulated only."""
from web_carrier import Lab,main,key

def test(path,mode):
    l=Lab()
    l.command(dict(op='experimental',profile=path.name))
    l.command(dict(op='restart'))
    l.running=False
    r=l.r
    l.advance(1000)
    target=1 if path.suffix=='.pk5' else 2
    for _ in range(3):
        if r.g.get(118)==target:break
        key(l,11)
    key(l,13)
    l.advance(1200)
    rows=[]
    def record(stage):
        rows.append(dict(build=path.name,stage=stage,ms=r.time,level=r.g.get(118),
            op=r.g.get(960),mode=r.g.get(110),fault=r.g.get(115),watts=round(r.plant.forward,1),
            temp=round(r.plant.temp,2),an0=r.p.adc[0],an5=r.m.adc[5],
            a=round(r.cooler.rpm[0]),b=round(r.cooler.rpm[2])))
    record('before')
    l.command(dict(op='signal',khz=7140,watts=2 if mode=='light' else (15 if path.suffix=='.pk2' else 60),
                   port=1,ant=1,r=50,x=0,enabled=True,ptt=True,sequence=True))
    if mode=='onset':
        for _ in range(50):
            l.advance(10)
            record('onset')
            rows[-1].update(cpu1=r.m.report()['fault'],cpu2=r.p.report()['fault'],
                            amps=r.board.amps,current_adc=r.p.adc[2],drive_adc=r.m.adc[4])
            if rows[-1]['cpu1'] or rows[-1]['cpu2']:break
        return rows[1:]
    for j in range(10):
        l.advance(500)
        record('TX')
    r.plant.speed=0
    for t in (35,45,60,70,72,73,76,85,95):
        r.plant.temp=t
        l.advance(400)
        record('step')
    l.command(dict(op='release'))
    r.plant.temp=23
    l.advance(1500)
    record('cooled')
    return rows

if __name__=='__main__':main(test)

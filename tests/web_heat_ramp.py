"""Separate the AN5 response from thermal inertia and carrier limits."""
from web_carrier import boot,key,signal,screen,sample,main
from feedback import demands

def test(path,mode):
    l=boot(path)
    r=l.r
    q=r.plant
    for _ in range(3):
        if r.board.power_index==(1 if path.suffix=='.pk5' else 2):break
        key(l,11)
    key(l,13)
    l.advance(1200)
    signal(l,2)
    l.advance(600)
    rows=[]
    # Hold the sensor and heatsink together. No writes to guest RAM.
    q.speed=0
    stages=[('up',range(24,117,2)),('down',range(114,23,-2))]
    if mode=='hold':
        stages=[('warm',[34,38,39,40,41,42,46]),('cool',[42,41,40,39,38,34]),
                ('hot',[76,88,106,116,120,125,130,135]),('recover',[30])]
    for direction,temps in stages:
        for temp in temps:
            q.fans.sensor=q.temp=temp
            l.advance(300 if mode=="ramp" else 1200)
            a,b=demands(r.p)
            rows.append(dict(build=path.name,direction=direction,**sample(l,int(r.time)),
                    demandA=round(100*a,1),demandB=round(100*b,1),
                    oc1=r.p.c.get(0x1F803020)&65535,oc2=r.p.c.get(0x1F803220)&65535,
                    operate=r.m.c.get(r.m.rf['op'])&255,live=int(r.board.live),lcd=screen(r.m)))
            if not r.board.live:return rows
    return rows

if __name__=='__main__':main(test)

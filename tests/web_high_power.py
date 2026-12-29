"""Virtual matched-load step and release. No device transport."""
import csv
from web_overdrive import Lab,ROOT,local_packages,ProcessPoolExecutor

def trial(path):
    lab=Lab()
    lab.install(path.read_bytes(),path.name)
    lab.running=False
    lab.advance(10500)
    lab.command(dict(op="key",key=13))
    lab.advance(1600)
    r=lab.r
    rows=[]
    seen=set()
    for k in range(4):
        if k:
            lab.command(dict(op="key",key=11))
            lab.advance(700)
        level=r.board.power_index
        if level in seen:continue
        seen.add(level)
        lab.command(dict(op="signal",khz=7140,watts=60,port=1,ant=1,r=50,x=0,enabled=True,ptt=True))
        lab.advance(500)
        m=r.m
        row=[path.name,level,r.plant.forward,r.board.amps,r.p.adc[2],*m.adc[:4],m.adc[8],int(r.plant.clipped),m.c.get(m.rf["op"])&255]
        lab.command(dict(op="release"))
        lab.advance(100)
        rows.append(row+[m.adc[0],m.adc[8]])
        lab.advance(400)
    return rows

if __name__=="__main__":
    with ProcessPoolExecutor(5) as pool,open(ROOT/"evidence/web-high-power.csv","w",newline="") as out:
        w=csv.writer(out)
        w.writerow("build level forward_w amps current_adc an0 an1 an2 an3 an8 clipped op release_an0 release_an8".split())
        rows=[]
        for group in pool.map(trial,local_packages(ROOT/"firmware").values()):
            w.writerows(group)
            out.flush()
            rows+=group
        print(len(rows),sum(r[-3] for r in rows),sum(r[-4] for r in rows))
        assert len(rows)==110 and all(r[2]>0 and r[3]>0 and r[-2]==0 and 0<r[-1]<r[9] for r in rows)

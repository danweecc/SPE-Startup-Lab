"""Simulated stock input warning at 7.14 MHz."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
import sys,re
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from web_lab import Lab,ROOT,local_packages


def trial(path):
    l=Lab()
    l.install(path.read_bytes(),path.name)
    l.running=False
    r=l.r
    def signal(w,peak=0):
        l.command(dict(op="signal",khz=7140,watts=w,peakW=peak,peakMs=40,port=1,ant=1,r=50,x=0,enabled=True,ptt=True))
    def op():
        return r.m.c.get(r.m.rf["op"])&255
    l.advance(10500)
    l.command(dict(op="key",key=13))
    l.advance(1600)
    signal(1,95)
    l.advance(60)
    assert l.drive_seen and not r.board.trip and r.plant.drive.power==1
    l.advance(390)
    initial=op()
    forward=r.plant.forward
    signal(95)
    l.advance(15)
    asserted=int("Drive trip" in r.board.trip)
    warning=False
    for delta in [135,100,100,350,500,1000]:
        l.advance(delta)
        if "OVERDRIV" in " ".join(l.snapshot()["lines"]):
            warning=True
    text=" ".join(" ".join(l.snapshot()["lines"]).split())
    return path.name,r.board.gain_db,initial,round(forward,2),asserted,op(),int(warning),text

if __name__=="__main__":
    import csv
    with ProcessPoolExecutor(5) as pool,open("evidence/web-overdrive.csv","w",newline="") as out:
        log=csv.writer(out)
        log.writerow("name gain operate forward trip final_op warning lcd".split())
        rows=list(pool.map(trial,local_packages(ROOT/"firmware").values()))
        log.writerows(rows)
        for row in rows:print(*row[:7])
    assert len(rows)==37 and all(r[2] and r[4] and not r[5] and (r[6] or "Standby" in r[7]) for r in rows)

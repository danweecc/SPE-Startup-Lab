"""Web signal, ALC cable and PA knee, emulator only."""
from web_overdrive import Lab,ROOT,local_packages,ProcessPoolExecutor
import csv
from web_rf import FrontEnd,LEVELS
from comparators import Comparators

def test_response():
    for family,levels in LEVELS.items():
        front=FrontEnd(family)
        for level,limit in enumerate(levels):
            values=[]
            for watts in (0,1,5,10,20,40,60,100,400):
                front.actual=watts
                values.append(front.output(15,level))
            assert values==sorted(values) and 0<=values[-1]<=limit+1e-8
            assert abs(values[-1]-limit)<.1 and 31.6<values[1]<31.7
    for watts in (80,95,120):
        f=FrontEnd(1)
        d=Comparators()
        f.actual=watts
        edges=[]
        for tick in range(120):
            if tick==80:f.actual=0
            prev=f.pin
            f.protect(.5,True,d)
            if prev!=f.pin:edges.append((tick+1)/2)
            if tick==0:assert d.inhibit==(watts>85)
        if watts==80:assert not edges
        else:assert len(edges)==2 and 40<edges[1]<50
        print(watts,edges,flush=True)

def trial(path):
    l=Lab()
    l.install(path.read_bytes(),path.name)
    l.running=False
    l.advance(10500)
    l.command(dict(op="key",key=13))
    l.advance(1600)
    rows=[]
    for connected in (False,True):
        l.command(dict(op="signal",khz=7140,watts=60,port=1,ant=1,r=50,x=0,enabled=True,ptt=True,alc=connected,alcDelay=3))
        l.advance(900)
        s=l.snapshot()
        rows.append([path.name,int(connected),l.r.board.power_index,l.r.m.pots[0],l.r.m.lines[6]&3,s["inputW"],s["alcV"],s["watts"],s["ceiling"],s["driveSeen"],s["adc"][4]])
        l.command(dict(op="release"))
        l.advance(1200)
    return rows

if __name__=="__main__":
    test_response()
    with ProcessPoolExecutor(5) as pool,open(ROOT/"evidence/web-rf-response.csv","w",newline="") as f:
        w=csv.writer(f)
        w.writerow("name cable level p0 route drive_w alc_v forward_w knee_w drive_trip an4".split())
        pairs=list(pool.map(trial,local_packages(ROOT/"firmware").values()))
        for pair in pairs:w.writerows(pair)
    assert len(pairs)==37
    for a,b in pairs:
        assert a[5]==60 and a[6]==0 and 0<b[5]<=60 and b[6]<=0 and not any(row[9] for row in (a,b)),(a,b)

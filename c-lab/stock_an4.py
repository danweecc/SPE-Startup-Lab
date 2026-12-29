"""Compare stock input ADC and independent RA14 on keyed checkpoints."""
import csv,sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from checkpoint import Checkpoint
from rf_identity import tasks,dis,read,configured
ROOT=Path(__file__).resolve().parents[1]
def sites(job):
    i,name,a,_=job
    z=dis(a)
    gp=65536+int(z[0x102c].split()[-1],0)
    pc=int(next(x for x in read("acquisition-sites") if x["build"]==name)["M_calls"].split()[0],16)
    slots=[z[k].split(", ")[1] for k in range(pc,pc+510,4) if z.get(k,"").startswith("sh ") and "($gp)" in z[k]]
    assert len(slots)==9
    return z,gp,slots[5 if name=="17_05_11_A.pk1" else 1],slots[6]
def trial(task):
    job,identity=task
    i,name,a,_=job
    z,gp,peak,mean=sites(job)
    addrs=[gp+int(x.split("(")[0],0) for x in (peak,mean)]
    fault=int(read("../evidence/history-guards")[i]['fault'],0)
    r=configured(job,cat=False,tuner=True)
    m,p=r.m,r.p
    m.ee[179 if name.endswith("pk1") else 156]=identity
    m.adc[5]=p.adc[0]=p.adc[8]=75
    p.adc[1:3]=[500,512 if name.endswith(('pk4','pk5')) else 0]
    def wait(ms):
        with r.cores(False):r.advance(r.time+ms)
    wait(3000)
    if "Standby" not in "".join(m.screen()):wait(8800)
    r.press(13)
    wait(900)
    results=[]
    for k in range(4 if "--low" in sys.argv else 3):
        if k:
            r.press(11)
            wait(650)
        if "--low" in sys.argv and k!=3:continue
        r.setptt(1)
        wait(140)
        cp=Checkpoint(r)
        for case in ['adc','pin']:
            cp.restore()
            m.adc[:5]=[180,8,180,8,0]
            if case=='pin':r.board.faults.add("Drive trip")
            with r.cores(False):
                for value in ([0,200,400,600,800,1023] if case=='adc' else [0]):
                    m.adc[4]=value
                    r.advance(r.time+(1300 if case=='pin' or value==1023 else 270))
                    results.append([name,identity,k,r.board.power_index,case,value,*[m.c.get(a)&65535 for a in addrs],
                                    m.port[0]>>14&1,m.c.get(fault)&2,m.c.get(m.rf['op'])&255,m.lines[5]>>1&1,m.pots[0]])
        cp.restore()
        r.setptt(0)
        wait(400)
    return results
if __name__=="__main__":
    ts=list(tasks(ROOT/"firmware"))
    suffix=""
    if "--low" in sys.argv:
        mid={r["build"] for r in read("power-study/power-path") if r["case"]=="default" and r["step"]=="0" and r["level"]=="1"}
        ts=[t for t in ts if t[0][1] in mid and not t[0][1].endswith("pk5")]
        suffix="-low"
    with ProcessPoolExecutor(4 if suffix else 6) as pool,open(ROOT/f"evidence/stock-an4{suffix}.csv","w",newline="") as f:
        w=csv.writer(f)
        w.writerow("name identity step level case adc peak mean ra14 fault operate rf1 p0".split())
        for n,rows in enumerate(pool.map(trial,ts)):
            w.writerows(rows)
            f.flush()
            if n%10==0:print(n,rows[-1],flush=True)
"""Offline AUTO stress. Build AUTO LCD, AUTO radio and fast_blocks.py first."""
import argparse, csv, sys, time, binascii
from collections import deque,Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from web_lab import Lab,Load,catalog
from radio_frames import frame

LOADS=[(82.8145,27.4115),(35,-22),(76,34),(39,-31),(87,18)]
REQ=bytes.fromhex("55555501a0a0")
FAULTS={1:"Drive trip",2:"SWR trip"}

def create(name,timed):
    lab=Lab()
    with patch("secrets.randbelow",side_effect=[123,456]):
        for i,v in enumerate(("1graphic","2auto"),1):
            lab.handle(dict(op="stage",side=i,variant=v),None,0,"")
        lab.handle(dict(op="program",profile=name),None,0,"")
    lab.running=False
    r=lab.r
    if timed:
        r.m.dispatch.baud[1]=115200
        r.p.dispatch.baud=[9600,9600]
    r.plant.drive.khz=14050
    return lab

def run(name,seconds,mask=0,at=None,timed=True,traffic=True,receiver=None,event_uart=False):
    lab=create(name,timed)
    r=lab.r
    g,m,p=r.g,r.m,r.p
    m.dispatch.event_uart=p.dispatch.event_uart=event_uart
    assert m.auto_native==p.auto_native
    packets=[[frame(dict(radio="ICOM",model_code=""),k+j) for k in (7140,14050)] for j in range(2)]
    cat=p.dispatch.incoming if timed else p.rx
    usb=m.dispatch.incoming[1] if timed else m.rx[1]
    baseline=bytes(m.ee)
    counts=Counter()
    score=deque(maxlen=10)
    peak=None
    seq=0
    latencies={}
    starts=[]
    pulses=[]
    samples=[]
    active=0
    due=1200
    prev=False
    previous_irq=0
    max_backlog=0
    clocks=time.perf_counter
    start=clocks()
    # t is the start of a 500 us step. For reproducible fault timing, pick
    # the busiest trailing 5 ms window ending with probe RF requested in
    # search one. Replay from reset, perturbing the *next* step only.
    limit=(at+600 if mask else 1200+seconds*2000)
    limit=(limit+39)//40*40
    for t in range(limit):
        if t==1200:
            start=clocks()
        if t%40==0:
            block=clocks()
            if traffic:
                parity=t//40%2
                for ch in (0,1):cat[ch].extend(packets[parity][ch])
                usb.extend(REQ)
        if t>=due and (not starts or not mask):
            r.plant.loads.profiles[1]=Load(*LOADS[len(starts)%len(LOADS)])
            r.press(9)
            starts.append(t)
            pulses.append(r.probe.pulses)
            due=limit+1
        if mask and t==at:
            assert m.lines[0]&8192 and g.get(109) and not g.get(132),(name,t,"replay diverged")
            for bit,line in FAULTS.items():
                if mask&bit:r.board.faults.add(line)
        if mask and t==at+8:r.board.faults.clear()
        lab.advance(.5)
        irq=sum(m.irqs.values())+sum(p.irqs.values())
        score.append(irq-previous_irq)
        previous_irq=irq
        tuning=bool(g.get(109))
        if tuning:
            active+=1
            if len(starts)==1 and m.lines[0]&8192 and t>=1240:
                candidate=(sum(score),score[-1],t+1)
                if peak is None or candidate>peak:peak=candidate
        if prev and not tuning:
            counts["ends"]+=1
            counts["multi"]+=r.probe.pulses-pulses[-1]>1
            finished=t+1
            due=finished+600
        prev=tuning
        if mask and t>=at:
            elapsed=(t+1-at)/2
            if not m.lines[0]&8192:latencies.setdefault("off",elapsed)
            if not r.probe.on:latencies.setdefault("quiet",elapsed)
            if g.get(115)&mask==mask and g.get(110)==6:latencies.setdefault("latched",elapsed)
            if "off" in latencies and m.lines[0]&8192:counts["reassert"]+=1
        if not m.lines.get(5,0)&2 or g.contacts():counts["unsafe"]+=1
        if r.probe.on and p.lines.get(1,0)&49152!=49152:counts["unsafe"]+=1
        if traffic:
            n=len(m.tx[1])//69
            if n>seq:
                data=bytes(m.tx[1][seq*69:(seq+1)*69])
                seq+=1
                if (data[:6]!=b"SP\x01\x01\x31\x00" or
                    int.from_bytes(data[10:14],"little")!=seq or
                    binascii.crc_hqx(data[:-2],65535)!=int.from_bytes(data[-2:],"little")):
                    counts["bad"]+=1
                if receiver:receiver(data)
                if data[56]==4:counts["tune_sp"]+=1
                if mask and t>=at and data[56]==6 and data[63]&mask==mask:
                    latencies.setdefault("reported",elapsed)
        if t%40==39:
            if traffic:
                if t>=1200:
                    counts["cat_checks"]+=2
                    for j,k in enumerate((14050,7140)):
                        if g.get(35+j)!=k+parity:counts["cat_miss"]+=1
                max_backlog=max(max_backlog,sum(len(q) for q in (*cat,usb,*p.rx,m.rx[1])))
            if t>=1200:samples.append((clocks()-block)*1000)
    elapsed=clocks()-start
    result=dict(name=name,engine="native" if m.auto_native else "reference",mask=mask,
                seconds=(limit-1200)/2000,speed=round((limit-1200)/2000/elapsed,4),
                p95_ms=round(sorted(samples)[int(.95*len(samples))],2),max_ms=round(max(samples),2),
                searches=len(starts),finished=counts["ends"],multi=counts["multi"],
                active_ms=active/2,pulses=r.probe.pulses,overlap=r.probe.overlap,unsafe=counts["unsafe"],
                cat_checks=counts["cat_checks"],cat_miss=counts["cat_miss"],backlog=max_backlog,
                requests=limit//40 if traffic else 0,frames=seq,bad=counts["bad"],tail=len(m.tx[1])%69,
                tune_frames=counts["tune_sp"],commits=g.get(132),changed=sum(a!=b for a,b in zip(baseline,m.ee)),
                saturated=sum(c.dispatch.stats["saturated"] for c in (m,p)),
                watchdog=int(m.dispatch.watchdog or p.dispatch.watchdog),lcd_overrun=int(m.panel_bus.overrun),
                main_fault=m.report()["fault"],peer_fault=p.report()["fault"],trip=g.get(115),
                int3=m.irqs[15],int4=m.irqs[19],reassert=counts["reassert"],
                peak_irqs=peak[0] if peak else 0,inject_ms=(at or (peak and peak[2]) or 0)/2,
                **{k+"_ms":latencies.get(k,"") for k in ("off","quiet","latched","reported")})
    if event_uart:result['coalesced']=p.dispatch.coalesced_uart
    return result

def batch(job):
    name,seconds=job
    clean=run(name,seconds)
    at=int(2*clean["inject_ms"])
    return [clean]+[run(name,seconds,mask,at) for mask in (1,2,3)]

if __name__=="__main__":
    args=argparse.ArgumentParser()
    args.add_argument("--all",action="store_true")
    args.add_argument("--seconds",type=int,default=10)
    args.add_argument("--workers",type=int,default=6)
    args.add_argument("--out",type=Path,required=True)
    a=args.parse_args()
    names=[x["name"] for x in catalog()] if a.all else ["08_06_26_A_V3.pk2"]
    with ProcessPoolExecutor(a.workers) as pool,a.out.open("w",newline="") as out:
        writer=None
        for rows in pool.map(batch,[(n,a.seconds) for n in names]):
            if not writer:
                writer=csv.DictWriter(out,fieldnames=rows[0])
                writer.writeheader()
            writer.writerows(rows)
            out.flush()
            print(rows[0]["name"],rows[0]["speed"],rows[0]["pulses"],flush=True)

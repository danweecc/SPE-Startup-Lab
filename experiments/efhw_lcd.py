"""June 2026 pk2 only. Record the 40 m LCD field every 500 microseconds."""
from concurrent.futures import ProcessPoolExecutor
import csv
from itertools import groupby
from pathlib import Path
from web_lab import Lab, Sweep, swr
from web_bench import image_snapshot

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/"hardware/efhw-bridge"
PKG=ROOT/"firmware/1.3K-FA/08_06_26_A_V3.pk2"


def changes(seq):
    return sum(a!=b for a,b in zip(seq,seq[1:]))


def trace(case):
    lab=Lab()
    lab.install(PKG.read_bytes(),PKG.name)
    lab.running=False
    r=lab.r
    m=r.m
    q=r.plant
    q.bridge_trim=case!="legacy"
    lab.advance(3500)
    if "CAT NONE" in str(m.screen()):
        lab.advance(9000)
    z=30+30j if case=="manual" else Sweep(ROOT/"web/sweeps/EFHW.s1p").impedance(7140)
    lab.command(dict(op="key",key=9))
    lab.advance(500)
    lab.command(dict(op="signal",enabled=True,ptt=True,ant=1,port=1,khz=7140,watts=5,r=z.real,x=z.imag))
    assert r.delta==18000
    samples=[]
    pixels={}
    with r.cores(False):
        for tick in range(1,120001):
            r.step()
            state=m.c.get(m.rf["state"])&255
            if not (m.c.get(m.rf["enable"])&255 and state<9):
                if samples:break
                continue
            if not samples and not q.forward:continue
            lcd=bytes(m.lcd[3510:3514])
            if not samples or lcd!=prev:
                value=m.screen()[7][30:34]
                raster=image_snapshot(r,False)
                pixels[value]=b"".join(raster[y*240+180:y*240+204] for y in range(56,64))
                prev=lcd
            samples.append((tick/2,*q.lc,round(swr(q.z),4),m.adc[0],m.adc[1],
                            m.c.get(m.rf["fast_swr"])&65535,
                            m.c.get(m.rf["antenna_swr"]+2)&65535,value))
        else:
            raise RuntimeError("No search exit")
    assert len(samples)>1000 and len(set(pixels.values()))==len(pixels)
    with (OUT/(case+"-changes.csv")).open("w",newline="") as dest:
        w=csv.writer(dest,lineterminator="\n")
        w.writerow("ms L C side network AN0 AN1 fast100 mean100 LCD".split())
        for i,row in enumerate(samples):
            if not i or row[1:]!=samples[i-1][1:]:w.writerow(row)
    screen=[s[-1] for s in samples]
    means=[s[-2] for s in samples]
    result=dict(load=case,start_ms=samples[0][0],end_ms=samples[-1][0],
                relay_changes=changes([s[1:4] for s in samples]),
                fast_changes=changes([s[-3] for s in samples]),
                meter_changes=changes(means),lcd_changes=changes(screen),
                lcd_values=len(set(screen)),lcd_min=min(screen),lcd_max=max(screen),
                longest_hold_ms=max(sum(1 for _ in g) for _,g in groupby(screen))/2,
                noncoincident_ms=sum(v!=f"{a/100:.2f}" for v,a in zip(screen,means))/2)
    result["stable_min"]=min(means)/100
    result["stable_max"]=max(means)/100
    result["max_meter_lag_ms"]=max(
        next(j for j,v in enumerate(screen[i:]) if v==f"{a/100:.2f}")/2
        for i,a in enumerate(means) if i and means[i-1]!=a)
    for ms in (85,120):
        counts=[changes(screen[p::2*ms]) for p in range(2*ms)]
        for offset in range(2*ms):
            # Ignore partial number redraws lasting a single quantum.
            stable=[v for v,_ in groupby(screen[offset::2*ms])]
            expected=[f"{v/100:.2f}" for v,_ in groupby(means)]
            it=iter(stable)
            assert all(value in it for value in expected)
        result["min_changes_"+str(ms)]=min(counts)
        result["max_changes_"+str(ms)]=max(counts)
    return result


if __name__=="__main__":
    OUT.mkdir(parents=True,exist_ok=True)
    with ProcessPoolExecutor(3) as pool:
        rows=list(pool.map(trace,["legacy","efhw","manual"]))
    with (OUT/"lcd.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,rows[0],lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
        print(rows)

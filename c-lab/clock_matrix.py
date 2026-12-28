"""Dual replacement guests, real UART paths, independent crystals. Offline only."""
import csv,sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from autonomous import Pair,IO
from oscillator import PLL
from radio_frames import frame


def trial(task):
    i,sign=task
    r=Pair(i,clocks=(PLL(ppm=30*sign,phase=.25,ppm_per_c=.25),
                     PLL(ppm=-30*sign,phase=.75,start_us=2000+sign*1000)))
    r.advance(2)
    assert r.m.defer_start and r.p.defer_start and not r.m.clock_writes
    r.advance(338)
    a,b=r.clocks
    for c in r.m,r.p:
        assert c.reset_sfr.unlock==0 and c.c.get(IO+0x84000)==3
        assert c.c.get(IO+0x81000)&4096 and not c.report()['fault'],(task,c.report())
    assert r.m.gpio.banks[3].odc&0x3c00==0x3c00
    assert r.m.gpio.level(0,14)=='Z' and r.m.gpio.level(5,1)=='H'
    assert r.p.gpio.level(5,12)=='Z'
    r.m.serial[1].send(bytes([85]*3+[1,160,160]),115200)
    for j in (0,1):
        r.p.serial[j].send(frame(dict(radio='ICOM',model_code=''),14050 if j else 7100),9600)
    r.advance(140)
    assert (r.get(35),r.get(36))==(14050,7100) and bytes(r.m.tx[1]).startswith(b'SP'),task
    count1,count2=a.count,b.count
    assert (count1,count2)==(r.m.now,r.p.now)
    a.temperature=45
    r.advance(880)
    assert abs(a.count-count1-440000*36*(1+a.ppm/1e6))<1.01
    assert not r.m.report()['fault'] and not r.p.report()['fault'],(task,r.wire.stats)
    assert not any(r.wire.stats[f"overflow{side}"] for side in (1,2)),r.wire.stats
    lost=1 if sign==1 else 2
    stopped,live=(r.m,r.p) if lost==1 else (r.p,r.m)
    stopped.domain.present=False
    at=stopped.now
    r.advance(100)
    assert stopped.now==at and stopped.dispatch.watchdog and live.report()['fault'],(task,live.report())
    assert not r.contacts() and r.m.lines[5]&2 and r.p.lines[1]&49152==49152
    stopped.domain.present=True
    r.advance(12,recover=True)
    assert stopped.domain.locks==2 and not r.contacts()
    return [i,r.profile.name,sign*30,-sign*30,count1,count2,r.wire.stats['frames'],
            round(33*2*(r.p.c.get(IO+0x5a30)+1)*1e6/b.pb_hz,4),
            lost,live.report()['fault'],stopped.domain.locks]


if __name__=='__main__':
    with ProcessPoolExecutor(6) as pool,Path(sys.argv[1]).open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id build ppm1 ppm2 count1 count2 frames transfer_us failed_cpu peer_fault locks'.split())
        tasks={(i,s):pool.submit(trial,(i,s)) for i in range(37) for s in (1,-1)}
        failures=[]
        for key,t in tasks.items():
            try:
                w.writerow(t.result())
                f.flush()
            except Exception as exc:
                print(key,repr(exc),flush=True)
                failures.append(key)
        if failures: raise RuntimeError(failures)

"""Independent replacement watchdog trial. All times are simulated ms."""
from concurrent.futures import ProcessPoolExecutor
import csv
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from warm_matrix import fixture,catalog,uart,transaction
from lab import IO


def trial(task):
    i,cpu,halt,*opts = task
    wire=bool(opts and opts[0])
    with TemporaryDirectory() as td:
        path=Path(td)/"lab"
        r=fixture(i,path,True,32,wire)
        uart(r,13)
        r.advance(360)
        r.dual_ptt(1,1,2)
        r.advance(80)
        assert r.mode=="TX" and r.pa.output["watts"]
        before=transaction(path)[2]
        first_off=both=last_rf=None
        def chips():
            return (r.m,r.p) if cpu==1 else (r.p,r.m)
        victim,other=chips()
        feeds=victim.wdt_feeds
        ticks=victim.irqs[0]
        live=other.wdt_feeds
        assert feeds and live and not r.reset_events
        victim.halted=halt
        victim.dispatch.stalled=not halt
        start=r.time
        for _ in range(240):
            r.step()
            if r.pa.output["watts"]:
                last_rf=r.time-start
            elif first_off is None:
                first_off=r.time-start
            if both is None and r.board_status()["mask"]==3:
                both=r.time-start
            assert not r.m.report()["permit"] and not r.p.report()["permit"]
        new,survivor=chips()
        assert not r.recovery_failed, r.notice
        assert len(r.reset_events)==1 and r.reset_events[0][1:]==(cpu,("WDTO",))
        assert r.reset_events[0][0]-start==32
        irq=victim.irqs[0]-ticks
        assert (irq==0 if halt else irq>0) and victim.wdt_feeds==feeds
        assert victim is not new and other is survivor and other.wdt_feeds>live
        assert new.c.get(IO+0xf600)&16 and new.report()["fault"]&128 and new.wdt_feeds
        assert both is not None and first_off is not None and (last_rf or 0)<first_off
        r.dual_ptt(0,1,2)
        r.advance(80)
        assert r.mode=="FAULT" and r.board_status()["mask"]==3
        assert not r.pa.output["watts"] and not r.get(960) and not r.get(992)
        assert transaction(path)[2]==bytes(r.m.ee)==before
        extra=[]
        if wire:
            assert new.c.get(0xa4)==1 and not new.report()["fault"]&256
            new.halted=True
            r.advance(80)
            locked,_=chips()
            assert locked is not new and locked.report()["fault"]&384==384
            assert locked.c.get(0xa4)==2 and locked.wdt_feeds>0
            assert not r.recovery_failed and r.wdt_trips[cpu-1]==2
            assert r.mode=="FAULT" and r.board_status()["mask"]==3
            assert transaction(path)[2]==bytes(r.m.ee)==before
            extra=[locked.c.get(0xa4),r.wire.stats["frames"]]
        return [catalog()[i]["name"],cpu,"stopped" if halt else "foreground",irq,32,
                first_off,both,r.mode,r.board_status()["mask"],"unchanged"]+extra


if __name__=="__main__":
    ids=[7] if "--one" in sys.argv else range(len(catalog()))
    wire='--framed' in sys.argv
    cases=[(i,c,h,wire) for i in ids for c in (1,2) for h in (False,True)]
    with ProcessPoolExecutor(6) as pool, open(sys.argv[1],"w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("build cpu hang irq_after_stop timeout_ms zero_rf_ms inhibit_ms mode mask eeprom".split()+(["guest_trips","frames"] if wire else []))
        for row in pool.map(trial,cases):
            w.writerow(row)
            f.flush()

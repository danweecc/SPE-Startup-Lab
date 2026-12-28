"""Concurrent synthetic dashboard, dual CAT, display and sequential storage/ATU phases."""
import csv,sys
from pathlib import Path
from tempfile import TemporaryDirectory
from concurrent.futures import ProcessPoolExecutor
from warm_matrix import catalog,fixture,transaction,frame
from serial_stress import traffic,check


def trial(task):
    i,period=task
    with TemporaryDirectory() as td:
        path=Path(td)/"lab"
        r=fixture(i,path,True,period,True)
        r.features_on(3)
        r.frequency(14060)
        r.advance(140)
        traffic(r)
        r.advance(100)
        m,p=r.m,r.p
        first=r.get(134)
        img=transaction(path,{"cat1":{"baud":19200}},True)[2]
        if img==r.snapshot[2]:
            img=transaction(path,{"cat1":{"baud":9600}},True)[2]
        r.stage_local(img,"watchdog")
        busy=tuning=cats=queries=0
        for j in range(1400):
            if j<1200 and j%60==0:
                m.dispatch.incoming[1].extend(frame(144 if queries%2 else 128))
                queries+=1
            if j<1200 and j%24==0:
                for k,khz in enumerate((7140,14060)):
                    p.dispatch.incoming[k].extend(f"FA{khz*1000:011d};".encode())
            if j==600:
                assert not r.get(137) and transaction(path)[2]==img
                r.put(111,9)
            if j==1000:
                r.forced=2
                r.apply_pins()
                r.forced=0
                r.apply_pins()
            r.step()
            busy+=r.get(137)==1
            tuning+=r.mode=="TUNING"
            cats+=(r.get(35),r.get(36))==(14060,7140)
        assert cats and busy and tuning and r.mode=="FAULT" and first!=r.get(134),(i,busy,tuning,r.mode,first,r.get(134),cats)
        assert not any(r.wdt_trips) and not r.recovery_failed and r.board_status()["mask"]==3
        assert m is r.m and p is r.p
        check(bytes(m.tx[1]),queries)
        return [catalog()[i]["name"],period,m.wdt_peak/36000,p.wdt_peak/36000,
                queries,len(m.tx[1]),cats,busy,tuning,r.wire.stats["frames"],r.mode]


if __name__=="__main__":
    tasks=[(i,w) for i in ([7] if "--one" in sys.argv else range(37)) for w in (16,32,64,128)]
    with ProcessPoolExecutor(8) as pool,open(sys.argv[1],"w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("build period_ms peak1_ms peak2_ms replies bytes cat_samples storage_samples tune_samples frames final".split())
        for row in pool.map(trial,tasks):
            w.writerow(row)
            f.flush()

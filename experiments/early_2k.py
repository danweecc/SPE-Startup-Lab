"""Offline web bench and independent endpoint checks for the G4FPH packages."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys
import csv
from web_lab import Lab
from flash import stock_catalog,halves,parse,digest
from rf_layout import route
from core_matrix import jobs
from rx28 import configured


def test(path):
    i,n,a,b=job=next(jobs(path))
    lab=Lab()
    lab.install(path.read_bytes(),n)
    lab.running=False
    lab.advance(3000)
    lab.snapshot()
    m=lab.r.m
    assert "Standby" in "".join(m.screen()),m.screen()
    assert route(m,m.rf)==(0,0,1),route(m,m.rf)
    r=configured(job,True,True)
    m=r.m
    with r.cores(False):
        r.advance(3000)
        boot=[str(k) for _,k,_,_ in m.changes]
        r.send(bytes.fromhex("fefe00a4000000251400fd"),1,True)
        r.advance(3400)
        assert "20 m" in "".join(m.screen())
        r.press(13)
        r.advance(4200)
        m.adc[:5]=[180,8,180,8,100]
        r.p.adc[1:3]=[480,20]
        r.setptt(1)
        r.advance(4650)
        assert not m.lines.get(5,0)&2 and m.c.get(m.rf['tx'])&255
        r.board.faults.add("Drive trip")
        for t in range(1,1801):
            r.advance(4650+t)
            if m.lines.get(5,0)&2:
                break
        assert t<1800
        r.advance(6450)
        assert "OVERDRIVING" in "".join(m.screen())
    return [i,n,' '.join(boot),t]


if __name__=='__main__':
    root=Path(sys.argv[1])
    paths=[next(root.rglob(x["name"])) for x in stock_catalog()[38:45]]
    previous=halves(parse((Path(__file__).resolve().parents[1]/"firmware/2K-FA/17_05_11_A.pk1").read_bytes()))
    with Path(sys.argv[2]).with_suffix(".diff.csv").open("w", newline="") as f:
        writer=csv.writer(f,lineterminator="\n")
        writer.writerow("build cpu1_pages cpu2_pages cpu1_changed cpu2_changed cpu1_sha256 cpu2_sha256".split())
        for path,spec in zip(paths,stock_catalog()[38:45]):
            raw=path.read_bytes()
            assert digest(raw)==spec["sha256"]
            current=halves(parse(raw))
            delta=[sum(x!=y for x,y in zip(a,b)) for a,b in zip(previous,current)]
            writer.writerow([path.name,*(len(b)//4096 for b in current),*delta,*map(digest,current)])
            previous=current
    with ProcessPoolExecutor(5) as pool:
        rows=list(pool.map(test,paths))
    with open(sys.argv[2],"w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("id build startup_writes first_rf1_high_ms".split())
        w.writerows(rows)

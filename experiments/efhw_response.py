"""Run stock June 2026 1.3K EFHW searches with independent RF effects."""
from concurrent.futures import ProcessPoolExecutor
from itertools import groupby
from pathlib import Path
import csv
import sys

from detector import Detector
from foldback import Foldback
from efhw_lcd import Lab, PKG, ROOT, Sweep, swr, changes


def trial(task):
    mode, seed, folder = task
    lab = Lab()
    lab.install(PKG.read_bytes(), PKG.name)
    lab.running = False
    r = lab.r
    m, q = r.m, r.plant
    q.bridge_trim = True
    lab.advance(3500)
    if "CAT NONE" in str(m.screen()):
        lab.advance(9000)
    z = Sweep(ROOT/"web/sweeps/EFHW.s1p").impedance(7025)
    lab.command(dict(op="key", key=9))
    lab.advance(500)
    if mode in ("noise", "response", "detector", "combined", "strong", "adc", "ripple"):
        q.bridge_response = Detector(seed, sigma=0 if mode in ("response","ripple") else .55,
                                     ripple=0 if mode in ("response","adc") else .015)
        q.bridge_transient = mode not in ("noise","adc","ripple")
    if mode in ("foldback","combined","strong","early"):
        q.foldback = Foldback(5/3 if mode in ("strong","early") else 2)
    lab.command(dict(op="signal", enabled=True, ptt=True, ant=1, port=1,
                     khz=7025, watts=15, r=z.real, x=z.imag))
    assert r.delta == 18000
    rows = []
    m.changes.clear()
    endpoint = None
    restore = []
    with r.cores(False):
        for tick in range(1,120001):
            r.step()
            state = m.c.get(m.rf["state"]) & 255
            if not (m.c.get(m.rf["enable"]) & 255 and state < 9):
                if rows:
                    break
                continue
            if not rows and not q.forward:
                continue
            if endpoint is None and m.c.get(0x3df)&255:
                endpoint=(tick/2,m.c.get(0x3d8)&65535,m.c.get(0x3de)&255,
                          m.c.get(0x3dc)&65535,m.c.get(0x3da)&255)
            digits = bytes(m.lcd[3510:3514])
            if not rows or digits != prev:
                lcd = m.screen()[7][30:34]
                prev = digits
            rows.append((tick/2,*q.lc,round(swr(q.z),5),round(q.forward,4),
                         *m.adc[:2],m.c.get(m.rf["fast_swr"])&65535,
                         m.c.get(0x344)&65535,lcd))
        else:
            raise RuntimeError(task)
        # State 9 can be observed before the returned side has settled.
        score=m.c.get(0x316)&65535
        if mode=="strong" and seed==1:
            for offset in range(300):
                g=m.c.get
                restore.append((tick/2+offset/2, g(0x2d8)&255,g(0x316)&65535,
                    g(0x3d8)&65535,g(0x7b2)&255,g(0x7b6)&65535,g(0x7b8)&255,
                    *q.lc,round(swr(q.z),5),len(m.changes)))
                r.step()
        else:
            r.advance(r.time+150)
        settled=round(swr(q.z),5)
        lc=q.lc
        r.setptt(0)
        r.advance(r.time+500)
        writes={int(addr,16):after for _,addr,_,after in m.changes}
        l,c,side=lc
        if endpoint:
            assert (endpoint[2:]==lc)==(endpoint[1]<score), (mode,seed,endpoint,score,lc)
        assert state==9 and [writes[a] for a in range(0x104a8,0x104ab)]==[
            l,c&255,(side<<6)|(c>>8)],(mode,seed,lc,writes)
        assert list(m.ee[0x104a8:0x104ab])==[l,c&255,(side<<6)|(c>>8)]
    if restore:
        with (folder/"restore.csv").open("w",newline="") as dest:
            w=csv.writer(dest,lineterminator="\n")
            w.writerow("ms state fast100 first100 workL workC workSide L C side SWR writes".split())
            w.writerows(row for i,row in enumerate(restore) if not i or row[1:]!=restore[i-1][1:])
    if seed == 1:
        with (folder/f"{mode}.csv").open("w",newline="") as f:
            w = csv.writer(f,lineterminator="\n")
            w.writerow("ms L C side SWR W AN0 AN1 fast100 meter100 LCD".split())
            w.writerows(row for i,row in enumerate(rows) if i==0 or row[1:]!=rows[i-1][1:])
    meter = [row[-2] for row in rows]
    return dict(mode=mode,seed=seed,state=state,ms=len(rows)/2,
                min_W=min(row[5] for row in rows if row[5]),
                contacts=changes([row[1:4] for row in rows]),
                updates=changes(meter),
                hold_ms=max(sum(1 for _ in g) for _,g in groupby(meter))/2,
                meter_min=min(meter)/100,meter_max=max(meter)/100,
                best_held=min(g[0][4] for g in (list(seq) for _,seq in
                    groupby(rows,key=lambda x:x[1:4])) if len(g)>=40 and g[-1][5]),
                before_exit=rows[-1][4],first_end_ms=endpoint[0] if endpoint else "",
                first100=endpoint[1] if endpoint else "",last100=score,
                firstLC="/".join(map(str,endpoint[2:])) if endpoint else "",
                final=settled,L=l,C=c,side=side,
                stored=bytes(writes[a] for a in range(0x104a8,0x104ab)).hex())


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True,exist_ok=True)
    modes = "baseline response foldback early noise detector combined strong adc ripple".split()
    tasks = [(m,s,folder) for s in range(1,6) for m in modes if s==1 or m in modes[4:]]
    with ProcessPoolExecutor(int(sys.argv[2]) if len(sys.argv)>2 else 6) as pool, (folder/"results.csv").open("w",newline="") as f:
        for i,row in enumerate(pool.map(trial,tasks)):
            if i==0:
                w = csv.DictWriter(f,row.keys(),lineterminator="\n")
                w.writeheader()
            w.writerow(row)
            f.flush()
            print(row,flush=True)

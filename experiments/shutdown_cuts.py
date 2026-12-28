"""Offline shutdown writes, prefix cuts and hypothetical separate logic rails."""
import csv
import math
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from core_matrix import jobs
from rx28 import configured
from calibration import inspect


def lcd(r):
    r.m.tx[1].clear()
    for _ in range(3):
        r.command(0x80)
        r.advance(r.time+430)
        buf = bytes(r.m.tx[1])
        i = buf.find(bytes.fromhex("aaaaaa6a0195fe01"))
        if i >= 0:
            f = buf[i:i+371]
            if len(f)==371 and sum(f[7:369]) & 65535 == int.from_bytes(f[369:371],"little"):
                return True
    return False


def baseline(j,seed=False):
    r = configured(j,cat=True,tuner=True)
    if seed:
        for f in inspect(r.m.spec["sha"],r.m.ee)["rows"]:
            a = int(f["ee"],16)
            if f["expected"] is None or f["field"] == "Hidden settings":
                continue
            v = f["expected"]
            if f["field"].startswith("LOW reduction"):
                v = 1
            width = len(f["raw"].split())
            r.m.ee[a:a+width] = int(v).to_bytes(width,"little",signed=v<0)
    r.board.schematic = True
    with r.cores(False):
        r.advance(4500)
        pre = bytes(r.m.ee)
        first = len(r.m.changes)
        r.press(10)
        r.advance(8500)
    assert not r.board.live
    writes = r.m.changes[first:]
    post = bytes(r.m.ee)
    fields = inspect(r.m.spec["sha"],pre)["rows"]
    cal = {int(f["ee"],16)+i for f in fields for i in range(len(f["raw"].split()))}
    return pre,post,writes,cal


def cuts(j):
    pre,post,writes,cal = baseline(j,sys.argv[3]=="seed")
    touched = {int(w[1],16) for w in writes}
    ee = bytearray(pre)
    rows = []
    changed = set()
    mixed = 0
    for k in range(len(writes)+1):
        if k:
            t,a,old,new = writes[k-1]
            a = int(a,16)
            assert ee[a]==old
            ee[a] = new
            if old!=new:
                changed.add(a)
        if ee!=pre and ee!=post:
            mixed += 1
        if k not in (0,len(writes)//2,len(writes)-1,len(writes)):
            continue
        r = configured(j,cat=True,tuner=True)
        r.m.ee[:] = ee
        r.board.schematic = True
        with r.cores(False):
            r.advance(4500)
            ok = lcd(r)
        rows.append([j[1],len(writes),k,round(t/36000-4500,3) if k else "",
                     len(touched & cal),len(changed & cal),
                     sum(ee[x]!=post[x] for x in touched),
                     sum(r.m.ee[x]!=post[x] for x in touched),
                     sum(r.m.ee[x]!=pre[x] for x in cal),
                     int(r.board.hold),int(ok)])
    assert ee==post
    return [row+[mixed] for row in rows]


def rails(j):
    pre,post,writes,cal = baseline(j)
    rows = []
    # Each CPU has its own assumed RC decay and brownout threshold.
    for fast in (0,1):
        for gap in (8,30,90):
            r = configured(j,cat=True,tuner=True)
            r.m.ee[:] = pre
            r.board.schematic = True
            with r.cores(False):
                r.advance(4500)
                r.press(10)
                r.advance(6100)
                r.io.set(4,True)
                r.advance(7800)
            assert r.board.live and not r.board.hold
            # Take over logic power from the default instantaneous model.
            r.board.schematic = False
            r.io.set(4,False)
            r.p.port[6] |= 32768
            times = [math.ceil(tau*math.log(3.3/v)*2)/2 for tau,v in
                     ((20,2.7),(140,2.3))]
            times = times[::1 if fast==0 else -1]
            for tick in range(gap*2):
                for i,t in enumerate(times):
                    if tick/2 == t:
                        r.hold_reset(i,True)
                r.step()
            held = list(map(int,r.held_reset))
            for i in range(2):
                r.hold_reset(i,False)
            r.io.set(4,True)
            r.board.schematic = True
            with r.cores(False):
                r.advance(r.time+4500)
                ok = lcd(r)
            rows.append([j[1],fast+1,gap,*times,*held,int(r.board.hold),int(ok),
                         int(bool(r.m.pm & 4)),sum(r.m.ee[x]!=pre[x] for x in cal)])
    return rows


if __name__ == "__main__":
    mode = sys.argv[3]
    fields = ("build writes prefix last_ms cal_touched cal_changed diff_complete diff_after_boot cal_diff_after_boot hold lcd mixed_prefixes"
              if mode in ("cuts","seed") else "build fast_cpu gap_ms bor1_ms bor2_ms reset1 reset2 hold lcd pm4 cal_diff")
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2],"w",newline="") as f:
        w = csv.writer(f,lineterminator="\n")
        w.writerow(fields.split())
        images = list(jobs(Path(sys.argv[1])))
        for rows in pool.map(cuts if mode in ("cuts","seed") else rails,images[:int(sys.argv[4])] if len(sys.argv)>4 else images):
            w.writerows(rows)
            f.flush()

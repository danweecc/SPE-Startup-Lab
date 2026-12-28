"""Positive controls for the two services intentionally gated in AUTO."""
from pathlib import Path
from tempfile import TemporaryDirectory
import csv, re, sys
from concurrent.futures import ProcessPoolExecutor
from unified import Unified, new_workspace
from settings import choices, transaction
from core_matrix import jobs
from rx28 import configured
from timeline import apply
from rx_power import trace


def original(job):
    r=configured(job,tuner=True)
    with r.cores(False):
        r.advance(2800)
        if 'CAT NONE' in str(r.m.screen()):
            r.advance(r.time+9000)
        apply(r,"load",[[1000,0,0],[60000,0,0]],7140,10)
        if r.m.rf["ptt_first"]:
            r.setptt(1)
            r.advance(r.time+300)
            r.press(9)
        else:
            r.press(9)
            r.advance(r.time+500)
            r.setptt(1)
        began=None
        start=r.time
        while r.time-start<8000:
            r.step()
            if r.m.c.get(r.m.rf["enable"])&255:
                if began is None:
                    began=r.time
            elif began is not None:
                return r.time-began
        raise AssertionError((job[:2],began,r.m.screen()))


def watch(i,path):
    new_workspace(path,i)
    r=Unified(path,True,strict=True)
    r.frequency(7140)
    r.load=complex(50,0)
    r.advance(190)
    r.panel_press(9)
    assert r.get(109)
    start=r.time
    while r.get(109) and r.time-start<8000:
        r.step()
    assert not r.get(109)
    elapsed=r.time-start
    option=next(x["option"] for x in choices(i) if x["radio"]=="FLEX-RADIO" and x["bit7"]!="1")
    transaction(path,dict(cat1=dict(radio="FLEX-RADIO",baud=9600,option=option)))
    r=Unified(path,True,strict=True)
    r.frequency(14050)
    r.put(153,1)
    r.p.dispatch.baud=[9600,9600]
    r.advance(190)
    assert b"PC;" in bytes(r.p.tx[1]),i
    r.p.dispatch.incoming[1].extend(b"PC073;")
    r.advance(40)
    r.panel_press(13)
    r.advance(150)
    r.panel_press(13)
    r.advance(120)
    changes=re.findall(rb"PC\d{3};",bytes(r.p.tx[1]))
    return elapsed," ".join(x.decode() for x in changes)


def trial(job):
    i,name=job[:2]
    with TemporaryDirectory() as td:
        a=watch(i,Path(td)/"offline")
    return [i,name,original(job),*a,trace(job,0)[-1]]


if __name__=="__main__":
    with ProcessPoolExecutor(6) as pool,open(sys.argv[2],"w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("profile build original_active_ms watch_remaining_ms watch_pc original_pc_values".split())
        for row in pool.map(trial,jobs(Path(sys.argv[1]))):
            w.writerow(row)
            f.flush()

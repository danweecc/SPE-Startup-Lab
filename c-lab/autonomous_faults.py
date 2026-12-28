"""Offline negative controls and reversible page test. No host state writes."""
from autonomous import Pair,catalog
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import csv
import sys


def check(i):
    r=Pair(i,True)
    m,p=r.m,r.p
    r.advance(600)
    assert r.get(954)==4 and bytes(m.ee)==r.base and m.eeops["pages"]==8
    assert len(m.changes)==512 and m.eeops["nack"]>0
    assert not m.report()["fault"] and not p.report()["fault"]
    assert not m.storage.pending
    page_result=[m.eeops["pages"],m.eeops["nack"]]
    result=[]
    for kind in ("missing","stuck","adc1","adc2"):
        r=Pair(i)
        m,p=r.m,r.p
        m.ee_absent=kind=="missing"
        m.storage.stuck=kind=="stuck"
        m.adc_stalled=kind=="adc1"
        p.adc_stalled=kind=="adc2"
        r.advance(80)
        fault=m.report()["fault"]
        assert fault & (64 if kind=="adc2" else 32),(i,kind,fault)
        assert m.report()["state"]==12 and m.lines[5]&2 and m.lines[6]&3==3
        assert not r.contacts() and p.lines[1]>>14&3==3
        assert bytes(m.ee)==r.base and not m.changes
        result.append(fault)

    r=Pair(i)
    m,p=r.m,r.p
    r.advance(320)
    assert r.get(110)==1
    # ASSERTING BOTH PTTs MUST NOT RELEASE EITHER INHIBIT.
    p.port[5]=p.port[3]=0
    tr=r.trace(60)
    assert all(k==0 and bias and mask==3 for t,k,bias,mask in tr)
    p.port[5],p.port[3]=4096,0x4000
    r.advance(40)
    assert r.get(110)==1
    # No timer edge means no work or watchdog feed even if scheduled.
    for c in (m,p):
        n=c.wdt_feeds
        c.step(1)
        assert c.wdt_feeds==n
    # Freeze CPU2 foreground only. Timer interrupts keep running.
    p.dispatch.stalled=True
    n=p.wdt_feeds
    irqs=p.irqs[0]
    r.advance(40)
    assert p.wdt_feeds==n and p.irqs[0]>irqs and m.report()["fault"]&1
    assert m.lines[5]&2 and not r.contacts() and m.lines[6]&3==3
    assert not m.changes and not p.changes
    return [i,catalog()[i]["name"],*page_result,*result,len(tr),p.irqs[0]-irqs,m.report()["fault"]]


if __name__=="__main__":
    with ProcessPoolExecutor(8) as pool,Path(sys.argv[1]).open("w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("profile build pages busy_nacks no_eeprom stuck_bus adc1 adc2 overlap_states stalled_irqs link_fault".split())
        for row in pool.map(check,range(37)):
            w.writerow(row)
            print(*row,flush=True)

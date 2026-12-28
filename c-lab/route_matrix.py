"""Validate transient AUTO routing from real UART parsing and disposable settings."""
import csv, sys
from concurrent.futures import ProcessPoolExecutor
from autonomous import Pair, catalog, layout
from settings import edit_image
from cat_compare import response
from policy import FIXED, TWO, addresses
from pin_supply import Supply


def run(job):
    i,mode=job
    r=Pair(i)
    config=dict(radio='ICOM',baud=9600)
    r.m.ee[:]=edit_image(i,bytes(r.m.ee),dict(cat1=config,cat2=config))[0]
    e=r.m.ee
    bands=layout(i)>>8&255
    base=0x8001 if bands==10 else 0x8100
    bank=int(mode=='bank')
    group=0 if i in TWO or i==11 else bank
    if i not in TWO:
        e[44]=bank
    slots=addresses(i,group)
    if mode in ('remote','so2r','conflict','combiner'):
        e[slots[{'remote':0,'so2r':1,'conflict':1,'combiner':2}[mode]]]=1
    if mode=='receive':
        e[slots[4]] &= 253
    if mode=='receive':
        e[base:base+4*bands]=bytes([1,0])*2*bands
    other=1 if mode in ('conflict','receive') else 2
    for side in range(2):
        start=base+2*bands*side
        e[start+4]=other
        e[start+8]=5 if mode=='remote' and (not side or i in TWO) else (2 if mode=='bank' and side else 1)
    initial=bytes(e)
    r.frequency_khz=0
    supply=Supply(i)
    def advance(n):
        r.advance(n,stimulus=supply)
    advance(320)
    for k,f in enumerate((14060,7140)):
        r.p.rx[1-k].extend(response('ICOM',f))
    advance(240)
    assert r.get(35)==14060 and r.get(36)==7140,(i,mode,r.get(35),r.get(36),r.get(56),r.m.report())
    route=r.get(1015)&255
    assert r.m.report()['antenna']==(5 if mode=='remote' else 2 if mode=='bank' else 1),(i,mode,r.m.report(),route,r.get(56))
    if mode=='so2r':
        assert route==0x21
    if mode=='conflict':
        assert route==1
    if mode=='combiner' and i in TWO:
        r.key(1)
        advance(100)
        assert not r.get(41)
    r.key(13)
    advance(360)
    r.p.port[5]=0
    advance(120)
    mask=r.p.lines[1]>>14&3
    assert mask==(3 if mode=='conflict' else 1),(i,mode,route,r.get(110),r.get(56),r.m.report(),mask)
    r.p.port[3]=0
    advance(20)
    assert r.p.lines[1]&49152==49152 and r.m.lines[5]&2
    assert initial==bytes(e)
    return [i,catalog()[i]['name'],mode,hex(route),mask,r.p.lines[1]>>14&3]


if __name__=='__main__':
    with ProcessPoolExecutor(7) as pool,open(sys.argv[1],"w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("profile build mode routes ptt1 overlap".split())
        tasks=[(i,k) for i in range(37) for k in ('so2r','conflict','combiner','remote','bank','receive')
               if k=='receive' or (k=='bank' and i not in TWO) or (i not in FIXED and k!='bank')]
        for row in pool.map(run,tasks):
            w.writerow(row)
            f.flush()

"""Validate transient AUTO routing from real UART parsing and disposable settings."""
import csv, sys
from concurrent.futures import ProcessPoolExecutor
from autonomous import Pair, catalog, layout
from settings import edit_image
from cat_compare import response
from policy import FIXED, TWO, addresses
from pin_supply import Supply


def run(job, dynamic=False):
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
    if dynamic:
        assert mode=='so2r'
        # Exercise the actual input selectors while both transmitters are muted.
        for side in (1,0):
            r.key(1)
            selectors=[r.m.lines[6]&3]
            for _ in range(280):
                advance(1)
                mask=r.m.lines[6]&3
                assert mask and r.m.lines[5]&2 and not r.contacts()
                if not selectors or selectors[-1]!=mask:
                    selectors.append(mask)
            assert selectors==[1+side,3,2-side],(i,side,selectors)
            assert r.get(41)==side and bool(r.m.lines[3]&128)==bool(side)
            assert r.m.report()['antenna']==side+1 and r.get(1015)&255==0x21
        # Change only the inactive radio. Same antenna must invalidate the pair.
        r.p.rx[0].extend(response('ICOM',14060))
        advance(140)
        assert r.get(1015)&255==1,(i,r.get(1015))
        r.p.rx[0].extend(response('ICOM',7140))
        advance(140)
        assert r.get(1015)&255==0x21
        # Refresh only the selected input for longer than the CAT expiry.
        for _ in range(3):
            r.p.rx[1].extend(response('ICOM',14060))
            advance(900)
        assert not r.get(36) and r.get(1015)&255==1,(i,r.get(36),r.get(1015))
        r.p.rx[0].extend(response('ICOM',7140))
        advance(140)
        assert r.get(1015)&255==0x21
    r.key(13)
    advance(360)
    r.p.port[5]=0
    advance(120)
    mask=r.p.lines[1]>>14&3
    assert mask==(3 if mode=='conflict' else 1),(i,mode,route,r.get(110),r.get(56),r.m.report(),mask)
    r.p.port[3]=0
    advance(20)
    assert r.p.lines[1]&49152==49152 and r.m.lines[5]&2
    if dynamic:
        r.p.port[3]=0x4000
        advance(60)
        assert r.p.lines[1]&49152==49152
        r.p.port[5]=4096
        advance(2700)
        assert not r.get(35) and not r.get(36) and not r.get(1015)&255
        assert r.p.lines[1]&49152==49152 and not r.contacts()
    assert initial==bytes(e)
    return [i,catalog()[i]['name'],mode,hex(route),mask,r.p.lines[1]>>14&3]


if __name__=='__main__':
    with ProcessPoolExecutor(7) as pool,open(sys.argv[1],"w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("profile build mode routes ptt1 overlap".split())
        tasks=[(i,k) for i in range(37) for k in ('so2r','conflict','combiner','remote','bank','receive')
               if k=='receive' or (k=='bank' and i not in TWO) or (i not in FIXED and k!='bank')]
        dynamic='--dynamic' in sys.argv
        if dynamic:
            tasks=[t for t in tasks if t[1]=='so2r']
        for row in pool.map(run,tasks,[dynamic]*len(tasks)):
            w.writerow(row)
            f.flush()

"""Exercise acquisition, override, recovery and verified return over UART and SPI."""
import re
from autonomous import Pair, catalog
from settings import layout, choices, edit_image
from pin_supply import Supply


def run(i,side=0,mode=1,scenario="normal",store=None):
    from build import ELFFile,image_file
    with image_file("2auto").open("rb") as f:
        sym=ELFFile(f).get_section_by_name(".symtab").get_symbol_by_name("power_audit")[0]
        address=(sym["st_value"]&0x1fffffff)+4*side
    radio=['','FLEX-RADIO','KENWOOD','YAESU','ICOM'][mode]
    row=next(x for x in choices(i) if x['radio']==radio and x['bit7']!='1'
             and (mode!=3 or x['model_code']=='13'))
    r=Pair(i,cat_power=True,radio_modes=(mode,mode),store=store,journal=bool(store))
    cfg=dict(radio=radio,model=row['model'],baud=9600,option=row['option'])
    if mode==4:
        cfg['civ']=0x64
    r.m.ee[:]=edit_image(i,bytes(r.m.ee),dict(cat1=cfg,cat2=cfg))[0]
    supply=Supply(i)
    def advance(n):
        r.advance(n,stimulus=supply)
    advance(380)
    if side:
        r.key(1)
        advance(500)
    port=1-side
    civ=mode==4
    prefix=bytes([254,254,100,224,20,10])
    query=prefix+b'\xfd' if civ else b'PC;'
    assert query in bytes(r.p.tx[port]),(i,side,mode,bytes(r.p.tx[port]))
    # Missing reply cannot authorize an override. Wait for a retry.
    if mode!=1:
        r.key(13)
        # Incomplete/bad digits and a frame for an unrelated address.
        r.p.rx[port].extend(bytes([254,254,224,101,20,10,1,0x73,253]) if civ else b'PC0x3;')
        advance(1500)
        tx=bytes(r.p.tx[port])
        assert tx.count(query)>=2 and not re.search(rb'PC[0-9]{3};',tx)
        if civ: assert tx.count(prefix)==tx.count(query)
    r.p.rx[port].extend(bytes([254,254,224,100,20,10,1,0x73,253]) if civ else b'PC073;')
    advance(80)
    if mode==1:
        r.key(13)
    advance(360)
    def answer(v):
        data=bytes([254,254,224,100,20,10,v//100,(v//10%10)*16+v%10,253]) if civ else b'PC%03d;'%v
        r.p.rx[port].extend(data)
        advance(32)

    def state():
        return r.p.c.get(address)>>24

    level=r.get(154)
    target=(255*level+50)//100 if civ else level
    original=173 if civ else 73
    permitted=not (mode in (2,3) and level<5)
    if permitted:
        assert state()==1,(mode,state(),bytes(r.p.tx[port]))
        answer(target)
        assert state()==2
    if scenario in ("feedback","feedback-edit"):
        assert mode==1 and permitted
        advance(1200)
        mark=len(r.p.tx[port])
        r.p.port[3 if side else 5]=0
        advance(190)
        assert r.get(110)==3,(i,r.get(110),r.m.report())
        before=r.m.pots[0]
        r.m.adc[2]=250
        r.m.adc[4]=80
        r.p.adc[2]=950 if r.family in (4,5) else 530
        advance(180)
        after=r.m.pots[0]
        assert after<before and r.get(110)==3,(i,before,after,r.get(110))
        assert not re.search(rb"PC[0-9]{3};",bytes(r.p.tx[port])[mark:])
        r.m.adc[2]=r.m.adc[4]=0
        r.p.adc[2]=512 if r.family in (4,5) else 0
        r.p.port[5]=4096
        r.p.port[3]=0x4000
        advance(400)
        lower=r.get(154)
        frames=bytes(r.p.tx[port])[mark:]
        assert lower<=target and (lower<target or target<=5),(i,target,lower,frames)
        assert query in frames,(i,target,lower,frames)
        if scenario=="feedback-edit":
            answer(64)
            advance(240)
            r.key(13)
            advance(400)
            assert state()==5 and not re.search(rb"PC[0-9]{3};",bytes(r.p.tx[port])[mark:])
            return [i,catalog()[i]["name"],side+1,before,after,target,lower,original,state()]
        answer(target)
        advance(240)
        if lower<target:
            assert state()==1,(i,target,lower,state(),bytes(r.p.tx[port])[mark:])
            answer(lower)
        assert state()==2
        r.key(13)
        advance(200)
        assert state()==3
        answer(lower)
        advance(160)
        answer(original)
        advance(100)
        assert state()==4 and not r.m.changes and not r.m.report()["fault"] and not r.p.report()["fault"]
        return [i,catalog()[i]["name"],side+1,before,after,target,lower,original,state()]
    if scenario.startswith("blackout"):
        from restart_store import RestartStore
        assert store.words[2*side]
        image=bytes(r.m.ee)
        store=RestartStore(store.path,i,store.identity[2])
        if scenario=="blackout-both":
            r.reset_cpu(1,independent=True)
            r.reset_cpu(2,independent=True)
        else:
            r=Pair(i,journal=True,cold=True,cat_power=True,radio_modes=(mode,mode),restart=image,store=store)
            supply=Supply(i)
        mark=len(r.p.tx[port])
        advance(950)
        def frames(): return bytes(r.p.tx[port][mark:])
        assert query in frames() and not re.search(rb'PC[0-9]{3};',frames()),(i,frames(),r.m.report(),r.p.report(),r.get(39+side),store.words)
        conflict=scenario=="blackout-edit"
        answer(59 if conflict else target)
        advance(180)
        if not conflict:
            assert b'PC073;' in frames() and query in frames().split(b'PC073;')[-1],(frames(),state(),r.m.report(),r.p.report())
            answer(original)
        advance(100)
        assert state()==(5 if conflict else 4) and not r.contacts() and bytes(r.m.ee)==image
        assert re.findall(rb'PC[0-9]{3};',frames())==([] if conflict else [b'PC073;'])
        assert not RestartStore(store.path,i,store.identity[2]).words[2*side]
        return [i,scenario,side,target,original,state(),r.contacts(),r.m.report()['fault'],r.p.report()['fault']]
    if scenario.startswith("peer-loss"):
        assert permitted
        cpu=int(scenario[-1])
        r.reset_cpu(cpu,independent=True)
        mark=len(r.p.tx[port])
        advance(900)
        def recovery_frames():
            return bytes(r.p.tx[port][mark:])
        expected=prefix+b'\x01\x73\xfd' if civ else b'PC073;'
        assert query in recovery_frames() and expected not in recovery_frames(),(i,cpu,mode,recovery_frames())
        answer(target)
        advance(180)
        assert expected in recovery_frames() and query in recovery_frames().split(expected)[-1],recovery_frames()
        answer(original)
        assert state()==4 and not r.contacts() and not r.m.changes
        return [i,cpu,side+1,radio,target,original,state(),r.m.report()['fault'],r.p.report()['fault']]
    if scenario.startswith("reset"):
        from reset_session import exercise
        assert mode==1 and not side
        return exercise(i,r,supply,target,original,int(scenario[5]),scenario[6:])
    before=bytes(r.p.tx[port]).count(query)
    r.key(13)
    advance(160)
    if permitted:
        assert state()==3 and bytes(r.p.tx[port]).count(query)>before
        if scenario=="drop":
            # Radio was disconnected during standby. No unverified increase.
            advance(1100)
            assert state()==3 and bytes(r.p.tx[port]).count(query)>before+1
        answer(59 if scenario=="edit" else target)
        if scenario=="edit":
            assert state()==5
        else:
            advance(140)
            if scenario=="drop":
                # First restoration command also disappeared.
                answer(target)
                advance(140)
            answer(original)
            assert state()==4,(mode,state(),bytes(r.p.tx[port]))
    tx=bytes(r.p.tx[port])
    changes=re.findall(rb'PC[0-9]{3};',tx)
    if civ:
        changes=[100*a+10*(b>>4)+(b&15) for a,b in re.findall(prefix+b'(..)' + bytes([253]),tx,re.S)]
        expected=[(255*level+50)//100,173]
    else:
        expected=[b'PC%03d;'%level,b'PC073;']
    if mode in (2,3) and level<5:
        expected=[]
    if scenario=="edit": expected=expected[:1]
    if scenario=="drop": expected+=expected[-1:]
    assert changes==expected,(i,side,mode,level,changes,r.m.report(),r.get(110),tx)
    assert not r.m.changes
    return [i,catalog()[i]['name'],side+1,radio,level,173 if civ else 73,len(changes),scenario,state()]


def cases():
    yield from original_cases()
    for i in range(37):
        modes=[1,2]
        if any(x['radio']=='YAESU' and x['model_code']=='13' and x['bit7']!='1' for x in choices(i)):
            modes.append(3)
        if (layout(i)&255)>=100:
            modes.append(4)
        for mode in modes:
            for side in (0,1):
                yield i,side,mode,('normal','drop','edit')[(i+side+mode)%3]


def original_cases():
    for i in range(37):
        yield i,0,1
        yield i,0,1,'drop'
        yield i,0,1,'edit'
        yield i,1,1
        yield i,0,2
        if any(x['radio']=='YAESU' and x['model_code']=='13' and x['bit7']!='1' for x in choices(i)):
            yield i,0,3
        if layout(i)&255>=100:
            yield i,0,4


def trial(args):
    return run(*args)


if __name__=='__main__':
    import sys,csv
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(7) as pool,open(sys.argv[1],"w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("profile build input radio target original set_restore_frames scenario audit".split())
        for row in pool.map(trial,dict.fromkeys(cases())):
            w.writerow(row)
            f.flush()

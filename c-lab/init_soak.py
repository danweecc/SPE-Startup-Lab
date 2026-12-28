"""Seeded AUTO Full workloads with independent tests of reset and cooling."""
import csv,sys
from random import Random
from concurrent.futures import ProcessPoolExecutor
from thermal_rig import Cooling
from probe_panel import PanelProbe
from autonomous import Pair
from radio_frames import frame


def run(i,cycles=2,clocked=False,events=False,load=82.8145+27.4115j,mixed=False):
    from oscillator import PLL
    clocks=(PLL(ppm=-30,ppm_per_c=.2),PLL(ppm=30,start_us=2500)) if clocked else None
    rng=Random(700+i)
    r=Pair(i,graphics=True,journal=True,cold=True,dark=bool(i%2),clocks=clocks,events=events)
    if mixed:r.m.storage.ticks_per_bit=96
    q=PanelProbe(i,dynamic=True)
    q.assign(1,load)
    plant=Cooling()
    def drive(r,us):
        q(r,us)
        plant(r,us)
        if clocked:r.clocks[0].temperature=25+plant.loss
    def advance(n,healthy=True):
        r.advance(n,stimulus=drive)
        assert not q.overlap and not r.m.panel_bus.overrun and r.get(252)!=10
        if healthy:
            assert not r.m.report()['fault'] and not r.p.report()['fault'],(i,r.n,r.m.report(),r.p.report())
    r.frequency_khz=14050
    advance(420)
    r.key(0xa3)
    r.key(9)
    advance(1500)
    assert r.get(132)==1,(i,r.get(132),q.pulses)
    for k in range(cycles):
        for key in [17,17,16,17,17]:
            r.key(key)
            advance(36)
        advance(400)
        assert r.get(132)==k+2,(i,r.get(132))
        plant.loss=rng.randrange(14,33)
        r.frequency_khz=rng.choice([7100,14050,18100,21200])
        for port in (0,1):
            data=frame(dict(radio='ICOM',model_code=''),r.frequency_khz)
            if clocked:r.p.serial[port].send(data,9600)
            else:r.p.rx[port].extend(data)
        advance(400)
        for _ in range(90):
            if r.get(1000)!=4 and r.get(110)==1: break
            advance(60)
        assert r.get(110)==1 and r.get(1000)!=4,(i,k,r.get(110),r.get(1000))
        r.key(13)
        advance(450)
        assert r.get(110)==2,(i,k,r.get(110),r.get(1000),r.get(1004),r.get(1))
        r.p.port[5]=0
        advance(rng.randrange(165,235))
        assert r.contacts()==3 and not r.m.lines[5]&2,(i,r.get(110),r.contacts())
        r.p.port[5]=4096
        advance(180)
        assert r.contacts()==0 and r.m.lines[5]&2
        r.key(13)
        advance(300)
        plant.loss=0
    assert min(plant.edges)>5 and r.get(135)>1
    saved=bytes(r.m.ee)
    temp=round(plant.heat,1)
    case=rng.choice(('fan','drive','swr','both')) if mixed else 'fan'
    if mixed:advance(rng.randrange(1,100))
    if case=='fan':
        plant.stall=1<<(i%4)
        advance(1600,False)
        assert r.p.report()['fault']
    else:
        mask=dict(drive=0x4000,swr=0x8000,both=0xc000)[case]
        if case!='both':
            # A single edge in quiet standby inhibits immediately but does
            # not qualify a latched fault. Exercise the same line in TX.
            r.m.port[0]&=~mask
            advance(4)
            assert r.m.lines[5]&2 and not r.contacts(),(i,case,'standby')
            r.m.port[0]|=mask
            advance(36)
            # Respect the same discharge lockout used by every earlier cycle.
            for _ in range(90):
                if r.get(1000)!=4 and r.get(110)==1: break
                advance(60)
            assert r.get(1000)!=4 and r.get(110)==1,(i,case,'discharge')
            r.key(13)
            advance(450)
            assert r.get(110)==2,(i,case,'operate',r.get(110))
            r.p.port[5]=0
            advance(rng.randrange(165,235))
            assert r.contacts()==3 and not r.m.lines[5]&2,(i,case,'key')
        r.m.port[0]&=~mask
        advance(4,False)
        assert r.m.report()['fault']&8 and r.m.lines[5]&2,(i,case,'inhibit')
        if case=='both':
            advance(80,False)
        else:
            r.p.port[5]=4096
            advance(180,False)
    assert r.m.report()['fault'] and not r.contacts() and r.m.lines[5]&2,(i,case,'release',r.contacts())
    assert saved==bytes(r.m.ee)
    b=Pair(i,cold=True,graphics=True,journal=True,restart=saved,clocks=clocks,events=events)
    b.advance(400,stimulus=Cooling())
    assert bytes(b.m.ee)==saved and not b.m.changes and not b.m.report()['fault'] and not b.p.report()['fault']
    if events:
        assert not any(r.wire.stats[k] for k in ('overflow1','overflow2','tx_full1','tx_full2'))
    return [i,cycles,r.n/2,temp,min(plant.edges),r.get(135),r.m.panel_bus.flips,q.pulses,r.get(132),r.p.report()['fault']]+([case,r.m.report()['fault']] if mixed else [])


if __name__=='__main__':
    with ProcessPoolExecutor(11 if '--all' in sys.argv and '--ids' not in sys.argv else 7) as pool,open(sys.argv[1],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        mixed='--mixed' in sys.argv
        w.writerow('id cycles ms hot_counts min_edges telemetry flips pulses commits cpu2_fault'.split()+(['cause','cpu1_fault'] if mixed else []))
        events='--events' in sys.argv
        clocked=events or '--clocks' in sys.argv
        ids=[4,7,8,6,25] if clocked and '--all' not in sys.argv else [31,1,9,*[n for n in range(37) if n not in (31,1,9)]]
        if '--ids' in sys.argv:
            ids=[int(x) for x in sys.argv[sys.argv.index('--ids')+1].split(',')]
        cycles=int(sys.argv[sys.argv.index('--cycles')+1]) if '--cycles' in sys.argv else (4 if clocked else 2)
        assert cycles>0
        futures={i:pool.submit(run,i,cycles,clocked,events,mixed=mixed) for i in ids}
        failed=[]
        for i,task in futures.items():
            try:
                w.writerow(task.result())
                f.flush()
            except Exception as e:
                print(i,repr(e),flush=True)
                failed.append(i)
        if failed: raise RuntimeError(failed)

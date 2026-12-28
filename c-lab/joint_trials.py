"""Time-resolved stimuli and independent watchdog resets on disposable guests."""
import csv, sys
from autonomous import Pair, catalog, layout
from concurrent.futures import ProcessPoolExecutor
from build import ELFFile, image_file


def handshake(r):
    for j,c in enumerate((r.m,r.p),1):
        with image_file(f"{j}auto").open("rb") as f:
            table=ELFFile(f).get_section_by_name(".symtab")
            def field(name):
                return c.c.get(table.get_symbol_by_name(name)[0]["st_value"]&65535)
            assert field("pair_good") and field("pair_seen")==15, (j,field("pair_seen"))
            age=(c.report()["ms"]-field("pair_last")) & 0xffffffff
            assert age < 12

def ready(i,word=None):
    r=Pair(i)
    if word is not None:
        bands=layout(i)>>8&255
        base=0x8001 if bands==10 else 0x8100
        r.m.ee[base:base+4*bands]=bytes([word,0])*2*bands
    r.advance(320)
    assert r.get(1015)&255==(word if word is not None else 0x21), (i,word,r.get(1015))
    r.key(13)
    r.advance(30)
    level=r.get(960)
    v=((300,350,480),(360,441,503),(320,380,480))[min(2,r.family-1)][level-1]
    r.p.adc[1]=round(v/0.782)
    r.advance(200)
    assert r.get(110)==2
    return r


def routing(i):
    out=[i,catalog()[i]['name']]
    for word in (0x12,0x01):
        r=ready(i,word)
        r.p.port[5]=0
        states=r.trace(160)
        masks={x[3] for x in states}
        assert masks==({3,1} if word==0x12 else {3}), (i,word,states)
        assert not r.m.changes and not r.p.changes
        out.extend((hex(r.get(1015)&255),min(masks),r.m.report()['fault']))
    return out


def pulse(i):
    r=ready(i)
    # Sweep ten start phases of a 100 us drive pulse in separate 2 ms windows.
    seen=[]
    for offset in range(0,250,25):
        t=r.n*500
        def inject(q,us):
            q.m.adc[4]=120 if offset<=us-t<offset+100 else 0
        r.advance(1,quantum_us=25,stimulus=inject)
        seen.append(int(bool(r.get(151))))
        r.advance(3,quantum_us=25)
        assert not r.get(151)
    assert 0<sum(seen)<len(seen),seen
    r.p.port[5]=0
    for _ in range(100):
        r.advance(1)
        if not r.m.lines[5]&2:
            break
    assert not (r.m.lines[5]&2) and r.p.lines[1]&49152==49152
    t=r.n*500
    def early(q,us):
        q.m.adc[4]=120 if us-t<1000 else 0
    r.advance(2,quantum_us=25,stimulus=early)
    assert r.m.lines[5]&2 and r.p.lines[1]&49152==49152
    r.m.adc[4]=0
    r.advance(40)
    assert r.get(110)==3
    t=r.n*500
    trip=[]
    def edge(q,us):
        q.m.port[0]=(q.m.port[0]|0x4000)^(0x4000 if 100<=us-t<200 else 0)
        if q.m.lines[5]&2:
            trip.append(us-t)
    r.advance(4,quantum_us=25,stimulus=edge)
    assert trip and r.m.report()['fault']&8 and r.p.lines[1]&49152==49152
    return [i,catalog()[i]['name'],''.join(map(str,seen)),sum(seen),trip[0]-100,r.m.report()['fault']]


def reset(job):
    i,side=job
    r=ready(i)
    r.p.port[5]=0
    r.advance(100)
    assert r.get(110)==3
    out=[i,catalog()[i]['name'],side]
    for attempt in (1,2):
        old=(r.m,r.p)[side-1]
        peer=(r.p,r.m)[side-1]
        old.halted=True
        for n in range(1,66):
            r.advance(1,recover=True)
            c=(r.m,r.p)[side-1]
            if c is not old:
                break
        assert n==64 and peer.report()['fault']&1
        frames=r.wire.stats['frames']
        r.advance(160,recover=True)
        handshake(r)
        faults=c.report()['fault']
        assert (r.p,r.m)[side-1] is peer and (r.m,r.p)[side-1] is c
        assert c.c.get(0xa4)==attempt and faults&128 and bool(faults&256)==(attempt==2)
        assert r.m.lines[5]&2 and r.p.lines[1]&49152==49152
        assert bytes(r.m.ee)==r.base and r.wire.stats['frames']>frames
        out.extend([n/2,faults,peer.report()['fault'],r.wire.stats['frames']-frames])
    return out


if __name__=='__main__':
    with ProcessPoolExecutor(7) as pool,open(sys.argv[1],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        if sys.argv[2]=='pulse':
            w.writerow('profile build phases hits pin_us fault'.split())
            data=pool.map(pulse,range(37))
        elif sys.argv[2]=='routing':
            w.writerow('profile build swapped mask faults single single_mask single_faults'.split())
            data=pool.map(routing,range(37))
        elif sys.argv[2]=='reset':
            w.writerow('profile build cpu ms1 fault1 peer1 frames1 ms2 fault2 peer2 frames2'.split())
            data=pool.map(reset,((i,c) for i in range(37) for c in (1,2)))
        else:
            raise ValueError(sys.argv[2])
        for row in data:
            w.writerow(row)
            f.flush()

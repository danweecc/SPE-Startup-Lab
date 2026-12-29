"""Observe AUTO Full guest plans through ELF symbols without state injection."""
from struct import unpack
from functools import lru_cache
from build import ELFFile,image_file
from autonomous import Pair
from cat_compare import response
from settings import edit_image
from capture_load import OUT
from concurrent.futures import ProcessPoolExecutor
import csv

@lru_cache(None)
def address():
    with image_file('1graphic').open('rb') as f:
        sym=ELFFile(f).get_section_by_name('.symtab').get_symbol_by_name('plan')[0]
        assert sym['st_size']==60
        return sym['st_value']&65535

def read(m):
    return unpack('<15I',bytes(m.u.mem_read(address(),60)))

def replay(args):
    i,case=args
    r=Pair(i,journal=True,graphics=True,rf_pickup=True)
    m=r.m
    cat=case.startswith('cat')
    if cat:m.ee[:]=edit_image(i,bytes(m.ee),dict(cat1=dict(radio='ICOM',baud=9600)))[0]
    if cat:
        # Distinct tuner fixtures for the two catalog numbering schemes.
        for sel in (60,80):
            a=65536+1024+3*sel
            m.ee[a:a+3]=bytes([17,37,65])
    r.advance(480)
    saved=bytes(m.ee)
    write=m.i2c.write
    events=[]
    def observe(t,x):
        if len(x)>=3 and x[0]>>1 in (32,33,34) and x[1] in (18,19):
            p=read(m)
            events.append((j,p[0],p[1],p[3]))
        write(t,x)
    m.i2c.write=observe
    changes=[]
    for j in range(420):
        if cat:
            updates={0:14060,40:21200,85:7140} if case=='cat_repeat' else {0:7140}
            if j in updates:r.p.rx[1].extend(response('ICOM',updates[j]))
        else:
            r.frequency_khz=50500 if j<144 else (14060 if case=='replace' else 0)
            m.adc[4]=46 if r.frequency_khz else 0
        r.advance(1)
        p=read(m)
        if not changes or p[:2]!=changes[-1][1][:2]:changes.append((j,p))
        assert not r.contacts() and m.lines[5]&2 and not m.c.get(0x118),(i,case,j)
    assert bytes(m.ee)==saved
    assert all(x[2]==3 for x in events),(i,case,events)
    assert [x[1] for x in events]==sorted(x[1] for x in events)
    fault=m.c.get(0x108)
    if cat:
        assert events and not fault and p[1]==4 and p[3]==7140,(i,case,p,events)
        assert p[9:13]==(1,17,293,1),(i,case,p)
        assert (m.i2c.word(33)&127,m.i2c.word(32)&1023)==(17,293),(i,case,p)
        if case=='cat_repeat':assert p[0]>=3,(i,p)
    else:
        assert not events,(i,case,events)
        if case=='loss':
            assert p[0]==1 and p[3]==50500 and not fault and not p[1] and any(x[1][1]==2 for x in changes),(i,case,changes)
        else:
            assert p[3]==14060 and fault==8 and r.get(130)==5,(i,case,changes)
    trace=' '.join(f'{(j+1)/2}:{p[0]}/{p[1]}/{p[3]}' for j,p in changes)
    return [i,case,p[0],p[1],p[3],p[6],p[7],p[9],p[10],p[11],p[12],p[13],fault,len(events),trace]

if __name__=='__main__':
    with ProcessPoolExecutor(8) as pool,(OUT/'plans.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id case generation phase khz row band ant L C placement bank fault writes history'.split())
        for row in pool.map(replay,[(i,c) for i in range(37) for c in ('cat','cat_repeat','loss','replace')]):
            w.writerow(row)
            f.flush()

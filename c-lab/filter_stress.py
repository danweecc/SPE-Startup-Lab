"""Seeded digital route and input stress, never connects to a serial port."""
from random import Random
from plans import Pair, edit_image, read, response, csv, OUT, ProcessPoolExecutor

def trial(args):
    i,case=args
    rnd=Random(37000+i)
    r=Pair(i,journal=True,graphics=True,rf_pickup=True,seeds=(300+i,400+i))
    m=r.m
    m.ee[:]=edit_image(i,bytes(m.ee),dict(cat1=dict(radio='ICOM',baud=9600)))[0]
    r.advance(480)
    saved=bytes(m.ee)
    events=[]
    orig=m.i2c.write
    def watch(t,x):
        if len(x)==3 and x[0]>>1 in (32,33,34) and x[1] in (18,19):
            events.append((j,read(m)[1]))
        orig(t,x)
    m.i2c.write=watch
    cat={0:14060}
    if case=='burst':
        for j in range(25,320,31):
            cat[j+rnd.randrange(14)]=rnd.choice((3600,7140,14060,21200,28500,50500))
        cat[330]=3600
    if case=='conflict':cat[55]=28500
    wrong=0
    for j in range(650):
        if j in cat:r.p.rx[1].extend(response('ICOM',cat[j]))
        if case=='burst':
            r.wire.delay=rnd.randrange(0,720)
        if case=='conflict':
            on=30<=j<115 or 140<=j<235
            r.frequency_khz=7140 if on else 0
            m.adc[4]=50 if on else 0
            r.wire.delay=rnd.randrange(0,1800)
        if case=='bad_gpio' and j==110:
            chip=m.i2c.chips[33 if r.family==1 else 34]
            chip.reg[21 if r.family==1 else 20]^=4
        r.advance(1)
        p=read(m)
        assert not r.contacts() and m.lines[5]&2 and not m.c.get(0x118),(i,case,j)
        if p[1]==4 and (m.i2c.word(33)>>10 if r.family==1 else m.i2c.word(34))!=p[8]:
            wrong+=1
    fault=m.c.get(0x108)
    assert bytes(m.ee)==saved and all(x[1]==3 for x in events)
    return [i,case,p[0],p[1],p[3],p[8],fault,len(events),wrong,sum(30<=j<115 or 140<=j<235 for j,_ in events) if case=='conflict' else 0]

if __name__=='__main__':
    with ProcessPoolExecutor(6) as pool,(OUT/'filter-stress.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id case generation phase khz filter fault writes mismatch_samples writes_under_drive'.split())
        for data in pool.map(trial,[(i,c) for i in range(37) for c in ('burst','conflict','bad_gpio')]):
            w.writerow(data)
            f.flush()

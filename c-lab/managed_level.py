"""Exercise overlapping CAT, level, antenna and manual L requests, offline."""
from plans import Pair, read, edit_image, response, OUT, csv, ProcessPoolExecutor

def trial(i):
    r=Pair(i,journal=True,graphics=True,rf_pickup=True,seeds=(i+11,i+100))
    m=r.m
    m.ee[:]=edit_image(i,bytes(m.ee),dict(cat1=dict(radio='ICOM',baud=9600)))[0]
    r.advance(480)
    before=bytes(m.ee)
    start=r.get(118)
    r.p.rx[1].extend(response('ICOM',14060))
    r.advance(30)
    busy=read(m)[1]
    r.key(11)
    r.advance(27)
    interim=r.get(118)
    r.advance(240)
    first=read(m)
    assert bytes(m.ee)==before
    r.key(4)
    r.advance(400)
    ant=read(m)
    changed=[a for a,v in enumerate(before) if v!=m.ee[a] and not 0xc000<=a<0xe900]
    assert all(a in (0x8109,0x800a) for a in changed),(i,changed)
    before=bytes(m.ee)
    r.key(6)
    r.advance(250)
    manual=read(m)
    r.key(12)
    r.advance(360)
    end=read(m)
    assert all(x[1]==4 for x in (first,ant,manual,end)),(i,first,ant,manual,end,m.report())
    assert first[3]==14060 and first[14]==(start+1)%(2 if i==25 else 3),(i,first,start)
    assert end[14]==r.get(118) and not m.report()['fault'] and not r.contacts()
    assert bytes(m.ee)==before and m.lines[5]&2
    return [i,busy,start,interim,first[14],first[8],first[9],ant[9],ant[10],manual[10],end[10],end[0],len(changed)]

if __name__=='__main__':
    with ProcessPoolExecutor(6) as pool,(OUT/'managed-level.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id phase initial during final filter ant next_ant L trim undo generation slot_bytes'.split())
        for x in pool.map(trial,range(37)):
            w.writerow(x)
            f.flush()

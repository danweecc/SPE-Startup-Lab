"""Compare stock pair and both mixed directions with identical no-drive stimuli."""
from concurrent.futures import ProcessPoolExecutor
import sys,csv
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from web_lab import Pair,catalog
from web_bench import guest
from mixed_spi import MixedRig
from rx28 import configured

def run(task):
    info,lib,side=task
    name=info['name']
    images=list(Pair().install(next(Path(lib).rglob(name)).read_bytes()))
    if side:
        images[side-1]=guest(side,'1graphic' if side==1 else '2auto').image
        r=MixedRig((info['id'],name,*images),side,True)
    else:
        r=configured((info['id'],name,*images),tuner=True)
    def advance(ms):
        for _ in range(ms*2):r.step()
    advance(3200)
    if "CAT NONE" in ' '.join(r.m.screen()):advance(5800)
    r.trace.clear()
    p=r.p
    p.adc[0]=82
    p.adc[8]=91
    p.adc[1:3]=[17,31]
    if name.endswith('.pk1'):p.adc[3:6]=[890,910,930]
    advance(450)
    def words():
        if side:return [(i,w) for _,i,w in r.trace if w]
        return [(i,w) for t in r.trace for i,w in enumerate(t[2:4],1) if w]
    last={(i,w>>26):w&0x3ffffff for i,w in words()}
    row=dict(name=name,auto=side)
    for src,k in [(1,k) for k in (33,34,35,50)]+[(2,k) for k in range(1,8)]:
        row[f't{k:02x}']=last.get((src,k),'')
    if side:
        a=r.summary()['audit']
        keys=range(1,8) if side==1 else (35,50)
        row['decoded']=int(all(a[k-1 if side==1 else 8+(k==50)]==last[src_id,k]
            for src_id,k in [(3-side,k) for k in keys] if (src_id,k) in last))
    for v in (1,3,2,0):
        r.trace.clear()
        r.setptt(v)
        advance(120)
        row[f'ptt{v}']=' '.join(str(w&3) for i,w in words() if i==2 and w>>26==16)
        row[f'mask{v}']=p.lines.get(1,0)>>14&3
        row[f'rf1_{v}']=r.m.lines.get(5,0)>>1&1
    row['fault']=r.summary()['fault'] if side else ''
    if not side:return row
    row['duty25']=row['duty75']=''
    if side==2:
        # Disturb the receiver in idle slots only. Never send synthetic
        # release/service probes to stock code or the paired AUTO protocol.
        for k in (48,53,63):
            for _ in range(40):
                r.step()
                if p.spi and p.spi[0]==0:break
            assert list(p.spi)==[0]
            p.spi[0]=k<<26
            advance(5)
        if info['id'] in (9,11):
            for n in (25,75):
                for t,high in ((0,1),(n,0),(100,1)):
                    p.port[3]=(p.port[3]&~4096)|(high<<12)
                    p.tach_edge(4,256*t/36000)
                    advance(2)
                advance(40)
                row['duty'+str(n)]=r.latest.get((2,4))
        r.fan_mask=0
        advance(320)
        a=r.summary()['audit']
        row.update(release=a[10],service=a[11],unknown=a[12],denied=a[13],reason=a[14],fan=a[15])
    else:
        r.link=False
        advance(475)
        row.update(release='',service='',unknown='',denied='',reason='',fan='')
    row.update(trip=r.summary()['fault'],rf1_end=r.m.lines.get(5,0)>>1&1,
               mask_end=p.lines.get(1,0)>>14&3,overruns=r.summary()['overruns'])
    return row
if __name__=='__main__':
    tasks=[(x,sys.argv[1],int(s)) for x in catalog() for s in sys.argv[3]]
    with ProcessPoolExecutor(7) as pool,open(sys.argv[2],'w',newline='') as f:
        for j,row in enumerate(pool.map(run,tasks)):
            if not j:
                w=csv.DictWriter(f,list(row),lineterminator='\n')
                w.writeheader()
            w.writerow(row)
            f.flush()

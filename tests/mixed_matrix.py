"""Exercise real stock and AUTO SPI2 endpoints without transmitting RF."""
import sys,csv
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from web_lab import catalog,Pair
from web_bench import guest
from mixed_spi import MixedRig

def run(task):
    info,lib,side=task
    name=info['name']
    stock=Pair().install(next(Path(lib).rglob(name)).read_bytes())
    images=list(stock)
    images[side-1]=guest(side,'1graphic' if side==1 else '2auto').image
    r=MixedRig((info['id'],name,*images),side,side==1)
    def advance(ms):
        for _ in range(ms*2):r.step()
    advance(3200)
    if side==2 and "CAT NONE" in ' '.join(r.m.screen()):advance(5800)
    initial=r.summary()
    if not initial['types'].get('1/35'):advance(750)
    initial=r.summary()
    before=' '.join(r.m.screen())
    r.setptt(1)
    advance(200)
    pressed=r.latest.get((2,16),-1)
    read=int(r.m.c.get(0x6040+4*37)) if side==1 else int('TX' in ' '.join(r.m.screen()))
    r.setptt(0)
    advance(750)
    released=r.latest.get((2,16),-1)
    r.press(17)
    advance(420)
    screen=' '.join(r.m.screen())
    changed=int(before!=screen)
    after=r.summary()
    r.link=False
    advance(475)
    lost=r.summary()['fault']
    return [name,side,r.n,initial['overruns'],after['overruns'],*[r.wire.stats[k] for k in [(1,33),(1,34),(1,35),(2,2),(2,5),(2,6),(2,7)]],after['received']>>26,pressed,read,released,changed,initial['fault'],after['fault'],lost,(r.m.lines.get(5,0)>>1)&1,r.p.lines.get(1,0)>>14&3,' '.join(before.replace('~',' ').split())[:64],' '.join(screen.replace('~',' ').split())[:64]]

if __name__=='__main__':
    tasks=[(info,sys.argv[1],side) for info in catalog() for side in (1,2)]
    with ProcessPoolExecutor(7) as pool,open(sys.argv[2],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('name replacement frames initial_overruns overruns config1 config2 mode adc cat1 cat2 health consumed_type press observed release lcd_change startup_fault fault lost_fault rf1 inhibit before after'.split())
        from concurrent.futures import as_completed
        jobs={pool.submit(run,t):t for t in tasks}
        rows=[]
        for future in as_completed(jobs):
            try:row=future.result()
            except Exception as e:
                print(jobs[future][0]['name'],jobs[future][2],repr(e),flush=True)
                continue
            rows.append(row)
            w.writerow(row)
            f.flush()
        assert len(rows)==74
        for row in rows:
            assert all(row[k]>0 for k in (5,6,7,8,9,11,12)), row
            assert row[3:5]==[0,0] and row[13:21]==[1,1,0,1,0,0,1,1], row

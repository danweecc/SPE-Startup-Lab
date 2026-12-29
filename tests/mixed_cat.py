"""CI-V frequency stimulus in both mixed SPI directions, disposable boards."""
import csv,sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from web_lab import catalog,Pair
from web_bench import guest
from mixed_spi import MixedRig
from settings import edit_image,layout

def run(task):
    info,lib,side=task
    name,i=info['name'],info['id']
    images=list(Pair().install(next(Path(lib).rglob(name)).read_bytes()))
    images[side-1]=guest(side,'1graphic' if side==1 else '2auto').image
    r=MixedRig((i,name,*images),side,side==1)
    cfg=dict(radio='ICOM',model='ALL',baud=9600,option='',civ=100)
    if not layout(i)&255:cfg.pop("civ")
    r.m.ee[:]=edit_image(i,bytes(r.m.ee),dict(cat1=cfg,cat2=cfg))[0]
    for j in range(7100):
        if j in (4600,5300,6000,6600):
            for ch,payload in [(1,'00 00 25 14 00'),(0,'00 00 10 07 00')]:
                r.p.rx[ch].extend(bytes.fromhex('fe fe 00 64 00 '+payload+' fd'))
                if side==1:r.p.flag(0x81040 if ch else 0x81030,512 if ch else 1<<27)
        r.step()
    addrs=[0x6040+4*k for k in (35,36)] if side==1 else r.m.rf['freq']
    result=[name,side,*[r.latest.get(k,'') for k in ((1,33),(1,34),(2,5),(2,6))],*[r.m.c.get(a) for a in addrs],
            int(addrs[0]==addrs[1]),r.summary()['fault'],r.summary()['overruns'],' '.join(r.m.screen()[-1].split())]
    if result[8] or (side==1 and result[5]==""):
        r.press(1)
        for j in range(1800):
            if j in (300,900,1500):
                for ch,payload in [(1,'00 00 25 14 00'),(0,'00 00 10 07 00')]:
                    r.p.rx[ch].extend(bytes.fromhex('fe fe 00 64 00 '+payload+' fd'))
                    if side==1:r.p.flag(0x81040 if ch else 0x81030,512 if ch else 1<<27)
            r.step()
        slot=int(side==1 and (2,6) in r.latest)
        return result+[r.latest.get((1,35),0)&1,r.latest.get((2,5+slot)),r.m.c.get(addrs[slot]),r.summary()['fault']]
    return result+['']*4
if __name__=='__main__':
    with ProcessPoolExecutor(7) as pool,open(sys.argv[2],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('name replacement config1 config2 cat1 cat2 ram1 ram2 shared fault overruns display active_after cat_after ram_after fault_after'.split())
        from concurrent.futures import as_completed
        jobs={pool.submit(run,(info,sys.argv[1],side)):(info['name'],side) for info in catalog() for side in (1,2)}
        failed=[]
        results=[]
        for future in as_completed(jobs):
            try:
                row=future.result()
                results.append(row)
                w.writerow(row)
            except Exception as e:failed.append(jobs[future]);print(jobs[future],repr(e),flush=True)
            f.flush()

        assert not failed,failed
        assert len(results)==74
        for row in results:
            assert row[4]==row[6]==14250 and row[9:11]==[0,0], row
            if row[8]:
                assert row[5]=='' and row[7]==14250 and row[-4:]==[1,7100,7100,0],row
            elif row[5]=='':
                assert row[1]==1 and row[7]==0 and row[-4:]==[1,7100,7100,0],row
            else:
                assert row[5]==row[7]==7100,row
        assert sum(row[5]=='' for row in results)==16

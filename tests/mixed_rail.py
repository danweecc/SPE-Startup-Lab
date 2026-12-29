"""Observe the virtual rail at both ends of the real mixed SPI2 exchange."""
from spi_compare import *
from mixed_supply import Mode,SupplyProbe,Evidence
from dataclasses import replace
def probe(task):
    info,lib,side=task
    n=info['name']
    images=list(Pair().install(next(Path(lib).rglob(n)).read_bytes()))
    images[side-1]=guest(side,'1graphic' if side==1 else '2auto').image
    r=MixedRig((info['id'],n,*images),side,True)
    r.probe=b=SupplyProbe(n)
    def wait(ms):
        for _ in range(ms*2):r.step()
    wait(3100)
    if not b.sample:wait(6000)
    assert b.sample and b.feedback is not None,n
    rows=[]
    for level in range(3):
        b.request=replace(b.sample,operate=1,power=level,alternate=0)
        r.setptt(1)
        wait(20)
        assert b.premature,(n,side,b.snapshot())
        wait(480)
        assert b.premature and 'rail_stable' in b.reason
        r.setptt(0)
        wait(100)
        assert b.settled>=50 and not b.premature,(n,side,b.snapshot())
        rows.append([n,side,level,b.target,round(b.rail,2),round(b.feedback,2),b.settled,r.summary()['fault']])
        assert 'inhibit_confirmed' in b.reason
    b.alarm=True
    wait(500)
    v=b.rail
    assert b.target==0 and 'protections_clear' in b.reason and 0<v<b.volts[-1]
    wait(3200)
    assert b.rail<.05 and b.feedback<.1,(n,b.snapshot())
    return [row+[round(v,2),round(b.rail,3)] for row in rows]
if __name__=='__main__':
    with ProcessPoolExecutor(7) as pool,open(sys.argv[2],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('name auto level target rail feedback stable_ms fault discharge_500 discharge_3700'.split())
        for rows in pool.map(probe,[(x,sys.argv[1],s) for x in catalog() for s in (1,2)]):
            w.writerows(rows)
            f.flush()

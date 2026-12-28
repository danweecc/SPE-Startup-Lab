"""Compare the same ATU image with stable and changed counter references."""
from sweep_pair import csv, sys, Sweep, Pair, Probe, ProcessPoolExecutor


def setup(i,load,ppm,image=None,store=None):
    pair=Pair(i,journal=True,restart=image,store=store)
    pair.frequency_khz=14050
    step=pair.divider.step
    pair.divider.step=lambda rig,khz:step(rig,khz*(1+ppm/1000000))
    q=Probe(i,load)
    pair.advance(400 if image else 240,stimulus=q)
    return pair,q


def trial(task):
    i,path=task
    z=Sweep(path).impedance(14050)
    r,q=setup(i,z,-50)
    r.key(9)
    for k in range(6000):
        r.advance(1,stimulus=q)
        if r.get(132): break
    assert r.get(132)==1
    target=q.relays.network
    rows=[]
    for ppm in (-50,0,50):
        p,probe=setup(i,z,ppm,bytes(r.m.ee))
        before=probe.relays.network
        p.key(9)
        p.advance(230,stimulus=probe)
        rows.append([i,r.get(65),r.get(101),hex(r.get(100)),ppm,p.get(65),p.get(101),
                     hex(p.get(100)),int(target==before),p.get(72),p.m.report()['fault']])
    return rows


if __name__=='__main__':
    with ProcessPoolExecutor(2) as pool,open(sys.argv[2],'w',newline='') as dst:
        w=csv.writer(dst,lineterminator='\n')
        w.writerow('id saved_khz saved_slot saved_address ppm restart_khz restart_slot restart_address recalled state fault'.split())
        for rows in pool.map(trial,[(i,sys.argv[1]) for i in (0,3,15,21)]):
            w.writerows(rows)
            dst.flush()

"""Keyed AUTO command states only. No RF source or physical port."""
import csv,sys
from concurrent.futures import ProcessPoolExecutor
from autonomous import Pair
from oscillator import PLL
def keyed(i, *, register_timing=False, rf_pickup=False):
    r=Pair(i,graphics=True,journal=True,events=True,rf_pickup=rf_pickup,register_timing=register_timing,clocks=(PLL(ppm=-30),PLL(ppm=30)))
    if rf_pickup:
        from plans import edit_image, response
        r.m.ee[:]=edit_image(i,bytes(r.m.ee),dict(cat1=dict(radio="ICOM",baud=9600)))[0]
    r.advance(340)
    if rf_pickup:
        r.p.rx[1].extend(response("ICOM",7100))
        r.advance(250)
    r.key(13)
    r.advance(40)
    level=r.get(960)
    targets=((300,350,480),(360,441,503),(320,380,480))
    volts=targets[min(2,r.family-1)][level-1]
    r.p.adc[1]=round(volts/0.782)
    r.advance(220)
    r.p.port[5]=0
    r.advance(150)
    assert r.contacts()==3 and not r.m.lines[5]&2 and r.p.lines[1]&0xc000!=0xc000,(i,r.contacts(),r.m.report(),r.p.report())
    return r


def trial(task):
    i,case=task
    r=keyed(i)
    saved=bytes(r.m.ee)
    side=int(case[-1]) if case[-1].isdigit() else 0
    if case.startswith('hang'):
        (r.m,r.p)[side-1].halted=True
    elif case.startswith('rail'):
        r.rail(side,0)
    elif case.startswith('reset'):
        r.reset_cpu(side,independent=True)
    elif case=='both':
        r.m.port[0]&=~0xc000
    times=[None]*3
    for n in range(1,161):
        if case=='spi':r.wire.drop_next=True
        if n==41 and case.startswith('rail'):r.rail(side,3300)
        r.advance(1,recover=True)
        for j,ok in enumerate((r.pad(1,5,1)=='H',r.pad(2,1,14)=='H' and r.pad(2,1,15)=='H',
                               not r.contacts() and not r.brownout[0])):
            if ok and times[j] is None:times[j]=n*.5
    return [i,case,*times,r.m.report()['fault'],r.p.report()['fault'],r.contacts(),
            int(bool(r.m.lines[5]&2)),(r.p.lines[1]>>14)&3,int(saved==bytes(r.m.ee))]


if __name__=='__main__':
    with ProcessPoolExecutor(6) as pool,open(sys.argv[1],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id case bias_off_ms inhibit_both_ms released_ms fault1 fault2 contacts bias_off inhibit_mask ee_equal'.split())
        cases='hang1 hang2 rail1 rail2 reset1 reset2 spi both'.split()
        tasks=[(i,k) for i in [7,4,8,6,25]+[j for j in range(37) if j not in (7,4,8,6,25)] for k in cases]
        failed=[]
        for t,future in [(t,pool.submit(trial,t)) for t in tasks]:
            try:w.writerow(future.result());f.flush()
            except Exception as e:failed.append(t);print(t,repr(e),flush=True)
        if failed:raise RuntimeError(failed)

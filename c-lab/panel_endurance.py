"""Seeded RF input and panel controls. No RF output or physical transport."""
import csv,sys,random
from concurrent.futures import ProcessPoolExecutor
from oscillator import PLL
from autonomous import Pair
from quiet_observer import QuietObserver
from continuous import IO


def run(i, observe=None):
    rng=random.Random(60200+i)
    r=Pair(i,graphics=True,journal=True,events=True,seeds=(3,7),clocks=(PLL(ppm=-30),PLL(ppm=30)))
    r.m.storage.ticks_per_bit=96
    r.advance(420)
    o=QuietObserver()
    original=bytes(r.m.ee)
    c=r.m
    def pwm():return [c.c.get(IO+k) for k in (0x3220,0x3420)]
    expected=[2640,3200]
    assert pwm()==expected and c.c.get(IO+0xa20)==3199
    transitions=[]
    def tick(**health):
        before=r.get(130)
        r.advance(1)
        after=r.get(130)
        if observe is not None:
            observe(r,after)
        if before!=after:
            transitions.append((r.n,before,after))
        return o.sample(r,**health)
    r.frequency_khz=0
    assert 'quiet evidence' in [tick() for _ in range(40)],(i,o.state,o.progress)
    r.key(0xa3)
    r.advance(20)
    controls=(0xa8,0xa9,0xab,0xac)
    silent=0
    for j in range(128):
        select=rng.randrange(4)
        r.key(controls[select])
        k=select//2
        delta=(1 if select%2 else -1)*(160 if k else 80)
        expected[k]=min(3200,max(0,expected[k]+delta))
        mode=j%4
        states=[tick(counter_ok=mode!=1,adc_ok=mode!=2,link_ok=mode!=3) for _ in range(rng.randrange(10,19))]
        if mode:
            assert 'quiet evidence' not in states,(i,j,mode,states)
        else:silent+=states.count('quiet evidence')
        assert pwm()==expected,(i,j,pwm(),expected)
        assert not r.contacts() and c.lines[5]&2 and not c.panel_bus.overrun
        assert not c.report()['fault'] and not r.p.report()['fault'],(i,j,c.report(),r.p.report())
    assert silent and r.get(135)>1 and bytes(c.ee)==original
    reports=r.get(135)
    for port,mask in ((5,4096),(3,16384)):
        r.p.port[port]&=~mask
        assert tick()=='activity'
        r.p.port[port]|=mask
    # Independent adverse run. Returning RF may legitimately trip guard_route.
    for k in range(5):
        c.adc[k]=12
        assert tick()=='activity'
        c.adc[k]=0
    for j in range(128):
        mode=j%8
        r.frequency_khz=rng.choice((1900,7100,14050,50500)) if mode==1 else 0
        c.adc[4]=12 if mode==2 else 0
        states=[tick() for _ in range(rng.randrange(10,19))]
        if mode in (1,2):assert 'quiet evidence' not in states
        assert not r.contacts() and c.lines[5]&2
        if c.report()['fault']:break
    trip=c.report()['fault']
    phase=r.get(130)
    if trip:assert trip==8 and phase==5,(i,j,trip,phase)
    c.adc[4]=r.frequency_khz=0
    c.port[0]&=~0xc000
    assert tick()=='activity'
    r.advance(6)
    assert c.report()['fault']&8 and c.lines[5]&2 and not r.contacts()
    c.port[0]|=0xc000
    r.reset_cpu(1,independent=True)
    assert tick()!='quiet evidence'
    r.advance(100)
    assert bytes(r.m.ee)==original and not r.contacts()
    failed=[edge for edge in transitions if edge[2]==5]
    prior=failed[0][1] if failed else -1
    # See guard_route in standby.c. No path from VERIFY to FAILED via
    # ROUTE in one call as the same quiet and ack values are reused.
    cause={1:'timeout',2:'timeout',3:'lost_confirmation',4:'lost_confirmation',-1:'none'}[prior]
    return [i,128,r.n/2,silent,reports,j+1,trip,phase,*expected,r.m.c.get(IO+0x3220),r.m.c.get(IO+0x3420),prior,cause,failed[0][0]/2 if failed else -1]


if __name__=='__main__':
    with ProcessPoolExecutor(4) as pool,open(sys.argv[1],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id commands ms quiet_samples reports rf_steps guard_fault phase oc2 oc3 restart_oc2 restart_oc3 prior_phase cause first_trip_ms'.split())
        for row in pool.map(run,range(37)):
            w.writerow(row)
            f.flush()

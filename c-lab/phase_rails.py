"""Local logic-rail fault injections. External EEPROM remains powered and idle."""
import csv,sys
from concurrent.futures import ProcessPoolExecutor
from autonomous import Pair
from oscillator import PLL


def run(task):
    i,side,staged=task
    if staged:
        import build
        build.OUT=build.ROOT/'build'/'paced'
    r=Pair(i,events=True,journal=True,clocks=(PLL(ppm=-30),PLL(ppm=30)))
    r.rail(side,0)
    for mv in (800,1800,2600,2700):
        r.rail(side,mv)
        r.advance(2)
        assert r.clocks[side-1].state=='reset'
    r.rail(side,3300)
    r.advance(350)
    chips=lambda:(r.m,r.p)
    saved=bytes(r.m.ee)
    assert not any(c.report()['fault'] for c in chips()),(i,side,'startup')
    for duration in (1,6,90):
        old=chips()[side-1]
        other=chips()[2-side]
        live=other.now
        r.rail(side,2000)
        at=old.now
        r.advance(duration)
        assert old.now==at and other.now>live and r.pad(side,5,1)=='Z'
        r.rail(side,2700)
        r.advance(2)
        assert old.now==at
        r.rail(side,3100)
        r.advance(5)
        assert old is chips()[side-1]
        r.advance(65)
        assert old is not chips()[side-1]
        assert not r.contacts() and saved==bytes(r.m.ee)
    c=chips()[side-1]
    c.halted=True
    r.advance(110)
    assert c.dispatch.watchdog and chips()[2-side].report()['fault']
    r.advance(80,recover=True)
    assert c is not chips()[side-1] and saved==bytes(r.m.ee) and not r.contacts()
    return [i,side,r.clocks[side-1].locks,r.wire.stats['truncated'],r.wire.stats['clock_loss'],
            r.m.report()['fault'],r.p.report()['fault'],int(saved==bytes(r.m.ee)),r.contacts()]


if __name__=='__main__':
    with ProcessPoolExecutor(2) as pool,open(sys.argv[1],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id side locks truncated clock_loss final_fault1 final_fault2 ee_equal contacts'.split())
        tasks=[(i,s,'--paced' in sys.argv) for i in (7,4,8,6,25) for s in (1,2)]
        for row in pool.map(run,tasks):
            w.writerow(row)
            f.flush()

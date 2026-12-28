"""Bench-only cold recovery after a core reset during CAT override and transfer."""
import csv, re, sys
from concurrent.futures import ProcessPoolExecutor
from auto_radio import run
from autonomous import Pair


def exercise(i,r,supply,target,original,cpu):
    image=bytes(r.m.ee)
    assert re.findall(rb'PC(\d{3});',bytes(r.p.tx[1]))==[b'%03d'%target]
    r.p.port[5]=0
    r.advance(14,stimulus=supply)
    assert r.contacts()==1,(i,cpu,r.contacts())
    r.reset_cpu(cpu,independent=True)
    mark=len(r.p.tx[1])
    def observe(n):
        for _ in range(n):
            r.advance(1,stimulus=supply)
            assert r.m.lines[5]&2 and r.p.lines[1]&49152==49152 and not r.contacts()&2
    observe(200)
    held=r.contacts()
    r.p.port[5]=4096
    observe(500)
    parked=r.contacts()
    tx=bytes(r.p.tx[1][mark:])
    assert not re.findall(rb'PC\d{3};',tx),tx
    assert not any(r.m.adc[:4]) and bytes(r.m.ee)==image and not r.m.storage.pending
    # External virtual power removal resets expanders too. Do not infer
    # mechanical position or issue live commands to recover a radio.
    cold=Pair(i,journal=True,restart=image,cat_power=True,radio_modes=(1,1),cold=True)
    from pin_supply import Supply
    cold.advance(500,stimulus=Supply(i))
    assert not cold.contacts() and cold.m.lines[5]&2 and bytes(cold.m.ee)==image
    assert not re.findall(rb'PC\d{3};',bytes(cold.p.tx[1]))
    return [i,cpu,original,target,held,parked,r.m.report()['fault'],r.p.report()['fault'],
            tx.count(b'PC;'),cold.contacts(),cold.m.report()['fault'],cold.p.report()['fault']]


def trial(t):
    i,cpu=t
    return run(i,scenario=f'reset{cpu}')


if __name__=='__main__':
    with ProcessPoolExecutor(5) as pool,open(sys.argv[1],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('profile reset original target held released fault1 fault2 queries cold_contacts cold_fault1 cold_fault2'.split())
        for row in pool.map(trial,[(i,cpu) for i in range(37) for cpu in (1,2)]):
            w.writerow(row)
            f.flush()

"""Offline CPU2 release expiry, with independent exciter response scenarios."""
import csv
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys
from active_faults import keyed
from budget_rf import trial
from coil_driver import Winding
from transfer_retention import Transfer
from radio_alc import Transceiver


def power_at(edge, mute, delay=2, fall=1, ignore=False, residual=0):
    # Replay the observed inhibit transition. No CAT, feedback or ALC.
    tx=Transceiver(inhibit_ms=delay,fall_ms=fall,ignore=ignore,
                   residual_w=residual,overshoot=0)
    tx.step(20,10,False)
    if mute is None or mute>=edge:
        return tx.power
    # Split at the end of the radio's response latency.
    remain=edge-mute
    if delay:
        tx.step(min(delay,remain),10,True)
    if remain>delay:
        tx.step(remain-delay,10,True)
    return tx.power


def probe(task):
    i,case,offset=task
    r=keyed(i,register_timing=True)
    def muted():
        return all(r.pad(2,1,k)=='H' for k in (14,15))
    # Exercise healthy traffic before fault injection.
    for n in range(36+offset):
        r.advance(1)
        assert not muted() and r.contacts()==3 and not r.p.report()['fault'],task
    saved=bytes(r.m.ee)
    if case=='reset':
        r.reset_cpu(1,independent=True)
    elif case=='rail':
        r.rail(1,0)
    elif case=='hang':
        r.m.halted=True
    elif case=='duplicate':
        # The SPI master keeps receiving an old, syntactically valid release.
        for _ in range(12):
            w=r.wire.frame[1]
            if w>>26==60 and w&8:
                break
            r.advance(1)
        assert w>>26==60 and w&8
        start=r.wire.start
        def replay():
            start()
            if r.wire.remaining:
                r.wire.frame=(r.wire.frame[0],w)
        r.wire.start=replay
    elif case=='miss':
        # Erase just one release word, leaving the reverse direction intact.
        start=r.wire.start
        def erase():
            start()
            if r.wire.remaining and r.wire.frame[1]>>26==60:
                r.wire.frame=(r.wire.frame[0],0)
                r.wire.start=start
        r.wire.start=erase
    else:
        raise ValueError(case)
    first=None
    banks=[Transfer(v,winding=Winding()) for v in ('low','high')]
    for n in range(161):
        if n==40 and case=='rail':
            r.rail(1,3300)
        t=n*.5
        for b in banks:
            b.sample(t,r.pad(1,3,6),r.contacts()&1)
        if muted() and first is None:
            first=t
        if first is not None:
            assert muted(),(task,t,'re-release')
        if n<160:
            r.advance(1,recover=True)
    equal=int(saved==bytes(r.m.ee))
    assert equal
    if case=='miss':
        assert r.wire.start==start and first is None and not r.p.report()['fault'],task
    else:
        assert first is not None and first<=3 and r.p.report()['fault']&1,(task,first)
    edge,late=[b.first(2) for b in banks]
    def ms(x):
        return None if x is None else round(x,3)
    watts=[] if edge is None else [round(power_at(edge,first,**kw),6) for kw in
        (dict(delay=0,fall=0),{},dict(delay=5,fall=2),dict(residual=.25),dict(ignore=True))]
    return [i,case,offset,first,ms(edge),ms(late),ms(banks[0].first(1)),
            r.p.report()['fault'],equal,*(watts or [None]*5)]


def closed_loop(task):
    return trial(task,electrical=True)


if __name__=='__main__' and '--drive' in sys.argv:
    with ProcessPoolExecutor(6) as pool,Path(sys.argv[1]).open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id case responsive bias_off_ms first_quiet_ms first_edge_ms edges drive_edge_W pa_edge_W commands ee_equal fault1 fault2'.split())
        for row in pool.map(closed_loop,[(i,'reset1',v) for i in range(37) for v in (0,1)]):
            w.writerow(row)
            f.flush()
elif __name__=='__main__':
    if not __debug__: raise RuntimeError('Assertions required')
    tasks=[(i,c,i%12) for c in ('reset','rail','duplicate','miss','hang') for i in range(37)]
    tasks.extend((4,'reset',j) for j in range(12) if j!=4)
    with ProcessPoolExecutor(6) as pool,Path(sys.argv[1]).open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id case offset_ticks mute_ms k3_low_ms k3_high_ms k15_ms fault2 ee_equal immediate_W typical_W slow_W residual_W ignored_W'.split())
        errors=[]
        for t,result in [(t,pool.submit(probe,t)) for t in tasks]:
            try:
                w.writerow(result.result())
                f.flush()
            except Exception as exc:
                errors.append((t,repr(exc)))
                print(errors[-1],flush=True)
        if errors:
            raise RuntimeError(len(errors))

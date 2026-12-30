"""Synthetic held PTT fault injections, sampled at 500 us. No physical IO."""
import csv, sys
from concurrent.futures import ProcessPoolExecutor
from math import exp
from active_faults import keyed
from auto_envelope import Envelope
from radio_alc import RadioALC
from relay_bank import Contacts, Timing


def trial(task,observer=None,*,electrical=False,floating="low"):
    i,case,obeys=task
    r=keyed(i,register_timing=electrical)
    radio=RadioALC('Connected' if obeys else 'Open cable')
    if electrical:
        from coil_driver import Winding
        from transfer_retention import Transfer
        transfer=Transfer(floating,winding=Winding())
        relay=transfer.bank
    else:
        relay=Contacts(Timing(5,3,.5))
    relay.actual.update({1:True,2:True})
    envelope=Envelope(r.profile)
    gain=1.
    saved=bytes(r.m.ee)
    moving=drive_at_edge=pa_at_edge=0
    first=quiet=off=None
    for n in range(-20,160):
        t=n*.5
        if n==0:
            assert r.contacts()==3 and r.pad(1,5,1)=='L', task
            if case.startswith('hang'):
                (r.m,r.p)[int(case[-1])-1].halted=True
            elif case.startswith('reset'):
                r.reset_cpu(int(case[-1]),independent=True)
            elif case.startswith('rail'):
                r.rail(int(case[-1]),0)
            elif case=='both':
                r.m.port[0]&=~0xc000
        if n==40 and case.startswith('rail'):r.rail(int(case[-1]),3300)
        if n>=0 and case=='spi':r.wire.drop_next=True
        at=t+10 if electrical else t
        count=len(relay.history)
        if electrical:
            transfer.sample(at,r.pad(1,3,6),r.contacts()&1)
        else:
            for bit in (1,2):relay.set(at,bit,r.contacts()&bit)
            relay.advance(at)
        mute=all(r.pad(2,1,b)=='H' for b in (14,15))
        drive=radio.step(.5,0 if obeys and mute else 10,1,r.m.lines[6],r.m.pots[0])
        # Unknown or floating RF1 is conservatively treated as requesting gain.
        on=r.pad(1,5,1)!='H' and not (case=='both' and n>=0)
        gain+=(float(on)-gain)*(1-exp(-.5/(.43 if on else .5)))
        pa=drive*10*gain if relay.actual[1] and relay.actual[2] else 0
        samples,amps=envelope.step(.5,pa,0,0,drive,48,on,1 if r.profile.identity==61 else 2)
        r.m.adc[:5]=samples
        if observer:observer(t,r.contacts(),drive,samples[0],samples[4])
        if n==-1:assert pa>0 and samples[0]>0,task
        if n>=0:
            if drive==0 and not samples[0] and quiet is None:quiet=t
            if not on and off is None:off=t
            if len(relay.history)>count:
                moving+=len(relay.history)-count
                if first is None:first=t
                drive_at_edge=max(drive_at_edge,drive)
                pa_at_edge=max(pa_at_edge,pa)
        r.advance(1,recover=True)
    return [i,case,obeys,off,quiet,first,moving,round(drive_at_edge,3),round(pa_at_edge,3),
            r.contacts(),int(saved==bytes(r.m.ee)),r.m.report()['fault'],r.p.report()['fault']]


if __name__=='__main__':
    with ProcessPoolExecutor(8) as pool,open(sys.argv[1],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id case responsive bias_off_ms first_quiet_ms first_edge_ms edges drive_edge_W pa_edge_W commands ee_equal fault1 fault2'.split())
        tasks=[(i,k,o) for i in range(37) for k in 'hang1 hang2 reset1 reset2 rail1 rail2 spi both'.split() for o in (0,1)]
        for row in pool.map(trial,tasks):
            w.writerow(row)
            f.flush()

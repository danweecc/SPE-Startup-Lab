"""Bench-only recovery after a core reset during CAT override and transfer."""
import csv, re, sys
from concurrent.futures import ProcessPoolExecutor
from auto_radio import run
from autonomous import Pair


def exercise(i,r,supply,target,original,cpu,case=""):
    image=bytes(r.m.ee)
    assert re.findall(rb'PC(\d{3});',bytes(r.p.tx[1]))==[b'%03d'%target]
    r.p.port[5]=0
    r.advance(14,stimulus=supply)
    assert r.contacts()==1,(i,cpu,r.contacts())
    if case=="keyed":
        r.advance(140,stimulus=supply)
        assert r.contacts()==3,(i,cpu,r.contacts())
    # Nonzero low bits ensure parking cannot erase the inductor bank.
    chip=r.m.i2c.chips[33]
    chip.reg[20]|=0x35
    coils=chip.reg[20]&127
    r.reset_cpu(cpu,independent=True)
    mark=len(r.p.tx[1])
    elapsed=0
    inhibit=None
    previous=r.contacts()
    def observe(n):
        nonlocal previous,elapsed,inhibit
        for _ in range(n):
            r.advance(1,stimulus=supply)
            elapsed+=1
            if r.m.lines[5]&2 and r.p.lines[1]&49152==49152:
                if inhibit is None: inhibit=elapsed/2
            else:
                assert case=='keyed' and inhibit is None and elapsed<=24,(cpu,elapsed,r.contacts())
            assert r.contacts() in (0,1,3) and r.contacts()<=previous
            previous=r.contacts()
    if case=="lost":
        advance=r.wire.advance
        r.wire.advance=lambda ticks:advance(ticks,stuck=True)
    observe(200)
    assert not re.findall(rb'PC\d{3};',bytes(r.p.tx[1][mark:]))
    held=r.contacts()
    assert held&1,(i,cpu,case,held)
    r.p.port[5]=4096
    if case=="rf":
        r.m.adc[2]=100
    observe(500)
    if case in ("lost","rf"):
        assert not re.findall(rb'PC\d{3};',bytes(r.p.tx[1][mark:]))
        assert r.contacts()==1
        return [i,cpu,case,r.contacts(),0]
    parked=r.contacts()
    tx=bytes(r.p.tx[1][mark:])
    assert not re.findall(rb'PC\d{3};',tx),tx
    assert not parked and chip.reg[20]==coils,(i,cpu,parked,chip.reg[20],tx)
    assert b'PC;' in tx,(i,cpu,tx)
    def answer(value):
        r.p.rx[1].extend(b'PC%03d;'%value)
        observe(200)
    if case and case!="keyed":
        if case=="edited": answer(59)
        elif case=="returned": answer(original)
        elif case=="silence": observe(1200)
        elif case=="rekey":
            r.p.port[5]=0
            answer(target)
        else: raise ValueError(case)
        output=bytes(r.p.tx[1][mark:])
        assert not re.findall(rb'PC\d{3};',output),(case,cpu,output)
        return [i,cpu,case,r.contacts(),output.count(b'PC;')]
    answer(target)
    output=bytes(r.p.tx[1][mark:])
    assert re.findall(rb'PC(\d{3});',output)==[b'%03d'%original],(i,cpu,output)
    assert b'PC;' in output.split(b'PC073;')[-1]
    answer(original)
    from build import ELFFile,image_file
    with image_file('2auto').open('rb') as src:
        sym=ELFFile(src).get_section_by_name('.symtab').get_symbol_by_name('power_audit')[0]
        record=r.p.c.get(sym['st_value']&0x1fffffff)
    assert record>>24==4 and record>>16&255==original,(i,cpu,hex(record))
    assert not any(r.m.adc[:4]) and bytes(r.m.ee)==image and not r.m.storage.pending
    # External virtual power removal resets expanders too. Do not infer
    # mechanical position from an output latch.
    cold=Pair(i,journal=True,restart=image,cat_power=True,radio_modes=(1,1),cold=True)
    from pin_supply import Supply
    cold.advance(500,stimulus=Supply(i))
    assert not cold.contacts() and cold.m.lines[5]&2 and bytes(cold.m.ee)==image
    assert not re.findall(rb'PC\d{3};',bytes(cold.p.tx[1]))
    return [i,cpu,original,target,held,parked,r.m.report()['fault'],r.p.report()['fault'],
            tx.count(b'PC;'),coils,record>>16&255,record>>24,inhibit,cold.contacts(),cold.m.report()['fault'],cold.p.report()['fault']]


def run_radio(args):
    return run(*args)


def trial(t):
    i,cpu,*case=t
    return run(i,scenario=f'reset{cpu}'+''.join(case))


if __name__=='__main__':
    with ProcessPoolExecutor(5) as pool,open(sys.argv[1],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        if '--radios' in sys.argv:
            w.writerow('id cpu input radio target original state fault1 fault2'.split())
            tasks=[(1,side,mode,'peer-loss'+str(cpu)) for mode in (1,2,3,4)
                   for side in (0,1) for cpu in (2,1)]
            for row in pool.map(run_radio,tasks):
                w.writerow(row)
                f.flush()
            sys.exit()
        if '--negative' in sys.argv:
            w.writerow('profile cpu case contacts queries'.split())
            for row in pool.map(trial,[(0,cpu,case) for cpu in (1,2)
                                      for case in ('edited','returned','silence','rekey','lost','rf')]):
                w.writerow(row)
                f.flush()
            sys.exit()
        w.writerow('profile reset original target held released fault1 fault2 queries coils restored verified_state inhibit_ms cold_contacts cold_fault1 cold_fault2'.split())
        for row in pool.map(trial,[(i,cpu,'keyed' if '--keyed' in sys.argv else '') for i in range(37) for cpu in (1,2)]):
            w.writerow(row)
            f.flush()

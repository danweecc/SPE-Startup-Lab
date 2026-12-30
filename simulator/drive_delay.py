"""Time stock CPU1 RA14 qualification and RF1 output on a synthetic keyed bench."""
import argparse
import csv
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from unicorn import UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE
from continuous import IO, PC, BASE
from checkpoint import Checkpoint
from fidelity_run import ROOT, resolve, save
from flash import stock_catalog, load
from rx28 import configured


def addresses(i,name):
    if i==37:
        # 2019 CPU1 +2E00 stores 500 to GP-7F3A, +2E10 reads GP-7DD8.
        return 0x236,0x398
    with (ROOT/'hardware/reset-study/protection-windows.csv').open() as f:
        ref=next(x for x in csv.DictReader(f) if x['build']==name and
                 x['pin']=='14' and x['case']=='hold')
    return int(ref['state'],16)+4,int(ref['fault_word'],16)


def keyed(task):
    i,name,path=task
    timer,fault=addresses(i,name)
    r=configured((i,name,*load(path)),cat=True,tuner=True)
    m,p=r.m,r.p
    m.adc[5]=p.adc[0]=p.adc[8]=75
    with r.cores(False):
        r.advance(3000)
        r.command(128)
        r.advance(r.time+250)
        r.send(bytes.fromhex('fefe00a4000000251400fd'),1,True)
        r.advance(r.time+300)
        r.press(17)
        r.advance(r.time+350)
        wait=max(350,r.key_duration(12)+225)
        r.press(12)
        r.advance(r.time+wait)
        r.press(13)
        r.advance(r.time+750)
        m.adc[:5]=[180,8,180,8,100]
        p.adc[1:3]=[480,530 if name.endswith(('pk4','pk5')) else 20]
        r.setptt(1)
        r.advance(r.time+450)
    assert not m.lines[5]&2 and not m.c.get(fault)&2 and m.pins(0)&16384, name
    return r,timer,fault


def trial(task):
    i,name,_=task
    r,timer,fault=keyed(task)
    m=r.m
    cp=Checkpoint(r)
    def port_a(u,op,a,size,value,data):
        if pulse and not m.pins(0)&16384 and 'read' not in times:
            times.update(read=step/2,read_pc=hex(u.reg_read(PC)-BASE))

    def port_f(u,op,a,size,value,data):
        if m.lines[5]&2 and 'rise' not in times:
            times.update(rise=step/2,write_pc=hex(u.reg_read(PC)-BASE),sfr=hex(a-IO))

    m.u.hook_add(UC_HOOK_MEM_READ,port_a,begin=IO+0x86010,end=IO+0x86013)
    m.u.hook_add(UC_HOOK_MEM_WRITE,port_f,begin=IO+0x86150,end=IO+0x8616f)
    rows=[]
    for phase,pulse in [(0,0),(0,40),(0,1800),(.5,1800)]:
        cp.restore()
        times={}
        peak=0
        with r.cores(False):
            step=0
            if phase:
                r.step()
            start=r.time
            if pulse:
                r.board.faults.add('Drive trip')
            for step in range(1,3601):
                if pulse==40 and step==81:
                    r.board.faults.discard('Drive trip')
                r.step()
                ms=r.time-start
                assert ms==step/2
                assert bool(m.pins(0)&16384)==(ms>pulse),(name,ms)
                count=m.c.get(timer)&65535
                if count:
                    peak=max(count,peak)
                    times.setdefault('arm',ms)
                if m.c.get(fault)&2:
                    times.setdefault('fault',ms)
                if not m.lines[3]&64:
                    times.setdefault('rd6',ms)
                if m.lines[5]&2:
                    times.setdefault('rf1',ms)
                if pulse==1800 and 'rf1' in times and 'fault' in times:
                    break
        assert ('rf1' in times)==('fault' in times)==(pulse==1800),(name,times)
        assert bool(peak)==bool(pulse) and peak in (0,80,100,200,500,1000),(name,peak)
        assert times.get('rise')==times.get('rf1') and bool(pulse)==('read' in times),times
        rows.append([i,name,phase,pulse,hex(timer),hex(fault),peak,
                     *(times.get(k,'') for k in ('arm','fault','rf1','rd6')),ms,
                     *(times.get(k,'') for k in ('read','read_pc','rise','write_pc','sfr'))])
    print(name,rows[2][6:10],flush=True)
    return rows


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    parser.add_argument('--library',type=Path,action='append',default=[])
    parser.add_argument('--workers',type=int,default=4)
    parser.add_argument('--ids',type=int,nargs='+')
    args=parser.parse_args()
    if not __debug__:
        parser.error('Enable assertions')
    os.environ['SPE_FAST']='native'
    jobs=[(a['id'],a['name'],resolve(a,[ROOT/'firmware',*args.library]))
          for a in stock_catalog() if not args.ids or a['id'] in args.ids]
    with ProcessPoolExecutor(args.workers) as pool:
        tasks=[pool.submit(trial,j) for j in jobs]
        rows=[row for t in tasks for row in t.result()]
    save(args.out,'id name phase_ms pulse_ms timer fault_word ticks armed_ms fault_ms rf1_ms rd6_ms observed_ms read_ms read_pc rise_ms write_pc sfr',rows)

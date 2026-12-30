"""Run from project root with simulator and root on PYTHONPATH, SPE_FAST=native."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import csv,sys
from web_lab import Lab,Sweep,stock_catalog,swr
from fw import dis
from unicorn.mips_const import UC_MIPS_REG_GP

def trial(task):
    path,case,out,timed,trim=task
    lab=Lab()
    lab.install(path.read_bytes(),path.name)
    r=lab.r
    lab.running=False
    m=r.m
    from relay_bank import Contacts
    r.plant.bridge_trim=trim
    r.plant.tuner_contacts=Contacts() if timed else None
    d=dis(lab.job[2])
    sites=[k for k,v in d.items() if v.startswith('jal ') and d.get(k+20)==v and d.get(k+4)=='move $a0, $zero' and d.get(k+12)=='addiu $a0, $zero, 1' and '0x21' in d.get(k-12,'')]
    lab.advance(3500)
    if 'CAT NONE' in str(m.screen()):lab.advance(9000)
    gp=m.u.reg_read(UC_MIPS_REG_GP)&65535
    a=m.rf['antenna_swr']
    fast=0
    if len(sites)==1:
        k=sites[0]
        stores=[d[j] for j in range(k-188,k,4) if d[j].startswith('sh ') and d[j].endswith('($gp)')]
        if stores:fast=gp+int(stores[-1].split(', ')[1].split('(')[0],0)
    assert fast==m.rf["fast_swr"] and fast, path.name
    z=Sweep(Path('web/sweeps/EFHW.s1p')).impedance(7140) if case=='efhw' else 30+30j
    signal=dict(op='signal',enabled=True,ptt=True,ant=1,port=1,khz=7140,watts=5,r=z.real,x=z.imag)
    if m.rf["ptt_first"]:
        lab.command(signal)
        lab.advance(300)
    lab.command(dict(op='key',key=9))
    if not m.rf["ptt_first"]:
        lab.advance(500)
        lab.command(signal)
    q=r.plant
    rows=[]
    def half(addr):return m.c.get(addr)&65535
    for ms in range(20,4020,20):
        lab.advance(20)
        b=m.i2c.word(33)
        lcd=m.screen()[-1]
        rows.append([ms,*q.lc,b&127,m.i2c.word(32)&1023,(b>>8)&3,round(swr(q.z),4),*m.adc[:4],half(fast) if fast else '',half(a+2),half(a),half(m.rf['state'])&255,lcd])
    with (out/(path.name+'-'+case+'.csv')).open('w',newline='') as dst:
        w=csv.writer(dst,lineterminator='\n')
        w.writerow('ms L C side outL outC sides network AN0 AN1 AN2 AN3 fast main antenna state lcd'.split())
        w.writerows(rows)
    assert fast and any(row[12] for row in rows), path.name
    return path.name,case,hex(fast),hex(a+2),hex(sites[0]),len(set(x[-1] for x in rows)),len(set(tuple(x[1:4]) for x in rows))

if __name__=='__main__':
    extra,out=map(Path,sys.argv[1:3])
    out.mkdir(parents=True,exist_ok=True)
    paths={p.name:p for p in Path('firmware').rglob('*.pk?')}
    paths[extra.name]=extra
    tasks=[(paths[s['name']],case,out,'--contacts' in sys.argv,'--trim' in sys.argv) for s in stock_catalog() for case in ['manual','efhw']]
    with ProcessPoolExecutor(int(sys.argv[3])) as pool:
        for v in pool.map(trial,tasks):print(*v,flush=True)

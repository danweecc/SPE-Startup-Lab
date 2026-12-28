"""Offline comparisons. Identical external stimuli with separate boot fixtures."""
from contextlib import nullcontext
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import csv,sys
from core_matrix import jobs
from rx28 import configured
from autonomous import Pair
from cat_compare import response
from settings import choices,edit_image
from pin_supply import Supply


def trial(task):
    job,stock,scenario=task
    i,name=job[:2]
    radio=scenario=='radio'
    r=configured(job,cat=False,tuner=True) if stock else Pair(i)
    m,p=r.m,r.p
    supply=Supply(i)
    if radio:
        row=next(x for x in choices(i) if x['radio']=='ELECRAFT' and x['bit7']!='1')
        cfg=dict(radio='ELECRAFT',model=row['model'],option=row['option'],baud=9600)
        m.ee[:]=edit_image(i,bytes(m.ee),dict(cat1=cfg,cat2=cfg))[0]
        m.ee[0x104b4:0x104ba]=bytes([4,22,0,12,90,0])
        r.frequency_khz=0
    m.adc[5]=p.adc[0]=p.adc[8]=75
    if stock:
        p.adc[1:3]=[500,512 if name.endswith(('pk4','pk5')) else 0]
    rows=[]
    def advance(ms):
        if stock:
            r.advance(r.time+ms)
        else:
            r.advance(2*ms,stimulus=supply)
    def send(data):
        if stock:
            r.send(data,1,True)
        else:
            p.rx[1].extend(data)
    def key(k):
        r.press(k) if stock else r.key(k)
    def observe(label,ms):
        start=len(p.tx[1])
        advance(ms)
        tx=bytes(p.tx[1][start:])
        rows.append([i,name,'original' if stock else 'AUTO',scenario,label,ms,
                     m.lines.get(5,0)>>1&1,p.lines.get(1,0)>>14&3,m.lines.get(3,0)>>6&1,
                     *(hex(m.i2c.word(k)) for k in (32,33,34)),tx.count(b'PC;'),
                     int(b'PC0' in tx or b'PC1' in tx),len(m.changes),
                     '' if stock else r.get(35),'' if stock else r.get(109),
                     '' if stock else m.report()['fault']])
    with r.cores(False) if stock else nullcontext():
        advance(2800 if stock else 160)
        if stock and 'CAT NONE' in ' '.join(m.screen()):
            advance(6300)
        if radio:
            for f in (7140,14060,7140):
                send(response('KENWOOD',f))  # Shared 11-digit FA frequency format.
                observe(str(f),180)
            key(13)
            observe('operate',300)
            send(b'PC073;')
            observe('power_reply',120)
            key(13)
            observe('standby_request',300)
            key(9)
            observe('tune_request',400)
        else:
            key(13)
            advance(800 if stock else 200)
            if stock:
                r.setptt(1)
            else:
                p.port[5]=0
            observe('keyed',100)
            assert not m.lines[5]&2,(i,scenario,stock)
            if scenario=='loss':
                if stock:
                    r.link=False
                else:
                    r.wire.delay=36000000
                observe('loss',80)
            else:
                m.adc[5]=320
                observe('hot',400)
                observe('held',800)
    return rows


if __name__=='__main__':
    with ProcessPoolExecutor(7) as pool,open(sys.argv[2],"w",newline="") as file:
        w=csv.writer(file,lineterminator="\n")
        w.writerow("profile build mode trial phase duration_ms rf1 mask rd6 exp20 exp21 exp22 pc_queries pc_set eeprom_changes auto_cat_khz auto_search auto_fault".split())
        for rows in pool.map(trial,((j,s,k) for j in jobs(Path(sys.argv[1])) for s in (True,False) for k in ('radio','loss','heat'))):
            w.writerows(rows)
            file.flush()

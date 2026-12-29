"""Replay command timelines under illustrative transfer contact delays."""
import csv
from itertools import groupby
from capture_load import OUT
from relay_qualification import assess,GROUPS
from radio_alc import Transceiver

def analyze(rows,delay):
    state=rows[0]
    events=[(int(x['us']),x) for x in rows[1:] if x['event']!='end']
    for t,row in events:
        for group in row['event'].split('+'):
            if group not in GROUPS:continue
            moving=set()
            for k in ('KIN','KOUT'):
                if any(k in e['event'].split('+') and t-delay<u<t+delay for u,e in events):
                    moving.add(k)
            paths,reason=assess(group,int(row['KIN']),int(row['KOUT']),moving=moving)
            yield [state['build'],state['target'],delay,t,group,row['KIN'],row['KOUT'],row['RF1'],
                   '+'.join(sorted(moving)) or '-', '+'.join(sorted(paths)) or 'none',reason]

def drive(rows,mode):
    # Reuse measured command states without feeding projections back to stock.
    # Repeated 0.1 ms updates include 20 ms of carrier before the change.
    source=Transceiver(ignore=mode=='ignores',alc_ms=15 if mode=='slow' else 3,
                        inhibit_ms=15 if mode=='slow' else 2,residual_w=.02 if mode=='tail' else 0)
    index=0
    for t in range(-20000,700001,100):
        if index+1<len(rows) and int(rows[index+1]['us'])==t:index+=1
        row=rows[index]
        power=source.step(.1,8,int(row['inhibit'])==3,rg=int(row['ALC_RG']),p0=int(row['P0']))
        if index and t==int(row['us']) and any(g in GROUPS for g in row['event'].split('+')):
            yield [row['build'],row['target'],t,row['event'],mode,row['inhibit'],round(power,6)]

if __name__=='__main__':
    with (OUT/'signals.csv').open() as f,(OUT/'group-paths.csv').open('w',newline='') as a,(OUT/'radio-paths.csv').open('w',newline='') as b:
        w,v=[csv.writer(x,lineterminator='\n') for x in (a,b)]
        w.writerow('build target travel_us command_us group kin kout bias_off moving paths concern'.split())
        v.writerow('build target command_us event mode mask exciter_w'.split())
        for _,seq in groupby(csv.DictReader(f),lambda x:(x['build'],x['target'])):
            rows=list(seq)
            for delay in (3000,6000,12000):w.writerows(analyze(rows,delay))
            for mode in ('tracks','slow','tail','ignores'):v.writerows(drive(rows,mode))

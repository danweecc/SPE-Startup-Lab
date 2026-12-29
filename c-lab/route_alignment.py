"""Alignment and sensitivity analysis. Digital events and modeled RF stay separate."""
import csv
from itertools import groupby
from pathlib import Path
from alc_micro import Loop

OUT=Path(__file__).resolve().parents[1]/'hardware/bounds-study'


def series():
    with (OUT/'signals.csv').open() as f:
        for key,rows in groupby(csv.DictReader(f),lambda r:(r['build'],r['target'])):
            yield key,list(rows)


def command(rows,field):
    return next((int(r['us']) for r in rows if field in r['event'].split('+')),None)


def estimate(rows,w):
    loop=Loop(us=10)
    # Start connected on input 1 with pre-existing drive. End 10 ms after last edge.
    transitions=[r for r in rows if r['event']!='end']
    changes={int(r['us']):r for r in transitions}
    row=rows[0]
    minimum=w
    first=min(int(r['us']) for r in transitions[1:])
    for t in range(-50000,int(transitions[-1]['us'])+10001,10):
        row=changes.get(t,row)
        drive=loop.step(w,int(row['P0']),not int(row['ALC_RG'])&1)
        if t>=first:
            minimum=min(minimum,drive)
    return round(minimum,6)


if __name__=='__main__':
    with (OUT/'alignment.csv').open('w',newline='') as f:
        out=csv.writer(f,lineterminator='\n')
        out.writerow('build target first_us P0_before P0_after P0_minus_first_us KIN KOUT RF1 RF0 RA7 inhibit min8_W min40_W'.split())
        for (name,target),rows in series():
            t=command(rows,'L' if target=='7160' else 'filter')
            p=command(rows,'P0')
            edge=next((r for r in rows if int(r['us'])==t),{})
            out.writerow([name,target,t,rows[0]['P0'],rows[-1]['P0'],p-t if p and t else None,
                          *(edge.get(field) for field in 'KIN KOUT RF1 RF0 RA7 inhibit'.split()),
                          *([estimate(rows,w) for w in (8,40)] if t else ['',''])])

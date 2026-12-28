"""Replay the existing 500 us pin traces. No RF/contact position inference."""
import csv, sys
from pathlib import Path
from collections import Counter

def windows(path):
    groups={}
    for r in csv.DictReader(path.open()):
        if r['stimulus']=='pin' and r['phase']=='ptt1':
            groups.setdefault((int(r['profile']),r['build']),[]).append(r)
    assert len(groups)==37
    for pair,rows in groups.items():
        def edge(test):
            return next(float(r['ms']) for r in rows if test(r))
        out=edge(lambda r:int(r['exp21'],16)&128)
        kin=edge(lambda r:int(r['rd6']))
        bias=edge(lambda r:r['rf1']=='0')
        grant=next((float(r['ms']) for r in rows if r['rb1415']=='1'),None)
        assert out<=kin
        yield [*pair,rows[0]['mode'],out,kin,bias,grant,kin-out,bias-kin,grant-kin if grant else None,
               *[round(grant-max(kin,out)-settle,2) if grant else None for settle in (6,12,14)]]

if __name__=='__main__':
    with open(sys.argv[1],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('profile build mode kout kin rf1_low input1_release stagger bias_gap release_gap margin6 margin12 margin14'.split())
        for stem in ('original','auto'):
            rows=list(windows(Path(__file__).resolve().parents[1]/'hardware'/'reset-study'/(stem+'-io.csv')))
            print(stem,Counter(tuple(r[3:7]) for r in rows))
            w.writerows(rows)

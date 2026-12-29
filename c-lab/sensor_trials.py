from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import csv
from autonomous import Pair
from sensor_report import query

def trial(i):
    rows=[]
    for case in ('short','counter','envelope','paired'):
        r=Pair(i,graphics=True,journal=True)
        r.frequency_khz=0
        r.advance(480)
        saved=bytes(r.m.ee)
        for n in range(1 if case=='paired' else 3):
            r.frequency_khz=0 if case=='envelope' else 7140
            r.m.adc[4]=46 if case in ('paired','envelope') else 0
            r.advance(3 if case=='short' else 66)
            r.frequency_khz=0
            if case=='paired':
                for code in (30,15,7,2):
                    r.m.adc[4]=code
                    r.advance(10)
            r.m.adc[4]=0
            r.advance(46)
            q=query(r)
            assert q['fresh'] and not r.contacts() and r.m.lines[5]&2 and bytes(r.m.ee)==saved,(i,case,n,q,r.m.report())
            rows.append([i,case,n+1,q['paired'],q['counter_only'],q['envelope_only'],q['flags']])
    return rows

if __name__=='__main__':
    with ProcessPoolExecutor(6) as pool,open('../hardware/bounds-study/health.csv','w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id case repetition paired counter_only envelope_only flags'.split())
        for rows in pool.map(trial,range(37)):
            w.writerows(rows)
            f.flush()

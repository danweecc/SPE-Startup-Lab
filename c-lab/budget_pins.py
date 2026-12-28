"""Join the stock activity sweeps to the startup and phase traces."""
import csv
from pathlib import Path
from collections import defaultdict

root=Path(__file__).resolve().parents[1]/'hardware'
def rows(name):
    with (root/name).open(encoding='utf-8-sig') as f:
        yield from csv.DictReader(f)


def audit():
    writes=defaultdict(list)
    for r in rows('init-study/writes.csv'):
        writes[r['id'],r['cpu'],r['source'],r['register']].append(int(r['value'],0))
    gpio={(r['build'],r['pad']):r['post_boot'] for r in rows('gpio-activity.csv') if r['cpu']=='1'}
    filters=defaultdict(list)
    for r in rows('filter-observed.csv'):
        filters[r['build']].append(r)
    for r in rows('phase-study/mapped.csv'):
        if (r['cpu'],r['pad'])!=('1','RA7'):continue
        i,b=r['id'],r['build']
        def last(cpu,src,reg):
            values=writes[i,cpu,src,reg]
            return hex(values[-1]) if values else '-'
        def init(src):
            return [last('1',src,k) for k in ('U1MODE','U1BRG','OC2CON','OC2RS','OC3CON','OC3RS')]
        channels=sorted({(x>>16)&15 for x in writes[i,'2','stock','AD1CHS']})
        f=filters[b]
        yield [i,b,*init('stock'),*init('auto'),gpio.get((b,'RG0'),'-'),gpio.get((b,'RA7'),'no row'),r['stock_role'],r['stock_TLOD'],r['auto_TLOD'],
               ' '.join(map(str,channels)),last('2','auto','AD1CSSL'),
               ' '.join(sorted({x['kind'] for x in f})),len(f),sum(x['match']=='1' for x in f)]


if __name__=='__main__':
    data=list(audit())
    assert len({r[0] for r in data})==len(data)==37
    with (root/'budget-study/pins.csv').open('w',encoding='utf-8',newline='') as out:
        w=csv.writer(out,lineterminator='\n')
        w.writerow(['id','build']+[s+'_'+k for s in ('stock','auto') for k in 'U1MODE U1BRG OC2CON OC2RS OC3CON OC3RS'.split()]+
                   'RG0 RA7 RA7_role RA7_stock RA7_auto stock_AN auto_scan filter_kind samples matches'.split())
        w.writerows(data)

"""Validate every input coordinate and join per-build tuning results."""
import csv,sys
from statistics import median
from collections import Counter
from pathlib import Path
from hashlib import sha256
from sweep_pair import points,extended,Sweep,catalog,BANDS
from tune_tables import tables


def read(path):
    with path.open() as src:
        return list(csv.DictReader(src))


def write(path,rows):
    with path.open('w',newline='') as out:
        w=csv.DictWriter(out,list(rows[0]),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)


def classify(r,stock):
    if r['result']=='route-unverified': return 'route-unverified'
    if stock:
        if r['result']=='state-exit':
            return {'9':'completed','12':'rejected','13':'signal-loss'}.get(r['state'],'other-exit')
        return r['result']
    if r['result']=='fault':
        return {'8':'protection','16':'invalid','32':'storage'}.get(r['state'],'fault')
    return r['result']


def summary(label,rows):
    eligible=[r for r in rows if r['stock']=='completed' and r['auto'] in ('saved','matched')
              and r['stock_final'] and r['auto_final']]
    def mid(key):
        return round(median(float(r[key]) for r in eligible),4) if eligible else ''
    def wins(k,other):
        return sum(float(r[k+'_final'])+0.01<float(r[other+'_final']) for r in eligible)
    d=dict(group=label,cases=len(rows),paired=len(eligible),
           stock_wins=wins('stock','auto'),auto_wins=wins('auto','stock'))
    for mode in ('stock','auto'):
        completed=[r for r in rows if r[mode] in ('completed','matched','saved')]
        d[mode+'_completed']=len(completed)
        d[mode+'_le1p5']=sum(bool(r[mode+'_final']) and float(r[mode+'_final'])<=1.5 for r in completed)
        for metric in ('final','ms','transitions','bits'):
            d[mode+'_median_'+metric]=mid(mode+'_'+metric)
    return d


def report(sweep,directory,out):
    directory,out=Path(directory),Path(out)
    out.mkdir(exist_ok=True,parents=True)
    source=Sweep(sweep)
    bands=points(sweep)
    regular={f for _,f,_ in bands}
    spans=tables()[0]
    digest=sha256(Path(sweep).read_bytes()).hexdigest()
    coverage=[]
    for f,g in zip(source.freq,source.values):
        count=sum(any(a<=f<=b for a,b,*_ in table) for table in spans)
        reason='non-passive' if abs(g)>=1 else 'standard' if f in regular else 'extended' if count else 'no-window'
        coverage.append(dict(khz=int(f),category=reason,profiles=count if abs(g)<1 else 0))
    print(digest,Counter(r['category'] for r in coverage))
    retry=directory/'route-5118.csv'
    retry_rows={(int(r['profile']),int(r['khz'])):r for r in read(retry)
                if r['preload']=='5350' and r['band']=='10' and r['antenna']=='1'
                and r['bypass']=='0' and r['reported']==r['khz']} if retry.exists() else {}
    joined=[]
    for i,spec in enumerate(catalog()):
        for prefix,expected in [('',bands),('edge-',list(extended(sweep,i)))]:
            pairs={}
            for mode in ('stock','auto'):
                raw=read(directory/f'{prefix}{mode}-{i:02d}.csv')
                pairs[mode]={int(r['khz']):r for r in raw}
                assert len(raw)==len(pairs[mode])==len(expected),(i,prefix,mode,len(raw),len(expected))
            for band,f,z in expected:
                item=dict(profile=i,build=spec['name'],group='extended' if prefix else 'standard',
                          metres=60 if band==10 else BANDS[band][0],
                          khz=f,R=round(z.real,5),X=round(z.imag,5))
                item['stock_preload']=''
                for mode in ('stock','auto'):
                    r=pairs[mode][f]
                    assert int(r['profile'])==i and r['build']==spec['name'] and abs(complex(float(r['R']),float(r['X']))-z)<1e-8
                    item['bare']=r['bare']
                    if mode=='stock' and r['result']=='route-unverified' and (i,f) in retry_rows:
                        r=retry_rows[i,f]
                        item['stock_preload']=r['preload']
                    item[mode]=classify(r,mode=='stock')
                    for k in ('state','ms','first_ms','final','transitions','bits','writes','L','C','side'):
                        item[mode+'_'+k]=r[k]
                joined.append(item)
    assert sum(r['profiles'] for r in coverage)==len(joined)
    stats=[]
    for key,ks in [('group',['all','standard','extended']),('profile',range(37)),('metres',[160,80,60,40,30,20,17,15,12,10])]:
        for k in ks:
            rows=[r for r in joined if k=='all' or r[key]==k]
            stats.append(summary(str(k) if key=='group' else rows[0]['build'] if key=='profile' else f'{k}m',rows))
    for mode in ('stock','auto'):
        print(mode,Counter(r[mode] for r in joined))
    print(stats[0])
    write(out/'coverage.csv',coverage)
    write(out/'comparison.csv',joined)
    write(out/'summary.csv',stats)


if __name__=='__main__':
    report(*sys.argv[1:])

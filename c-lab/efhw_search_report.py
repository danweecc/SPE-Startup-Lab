"""Validate results and assemble offline reports for the June V3 ATU study."""
import sys
from collections import Counter
from pathlib import Path
from statistics import median
from efhw_bridge_report import read, write
from efhw_points import points, ROOT
from efhw_variants import CURVES
from efhw_bench import SWEEP, Sweep
from plant import swr, network


def verify(row,z):
    key=row.get('outcome',row.get('result'))
    auto=row.get('engine',row.get('mode')) in ('auto','fine','release','fixed','adaptive')
    ok=(auto and row['state']=='0' and key in ('saved','matched')) or (
        not auto and row['state']=='9' and key=='state-exit')
    if ok:
        lc=[int(row[k]) for k in ('L','C','side')]
        expected=swr(network(int(row['khz']),z,*lc))
        assert abs(expected-float(row['final']))<.00006, (row,expected)
    elif auto:
        assert int(row['writes'])==0, row
    row.update(completed=int(ok),usable=int(ok and float(row['final'])<=1.5))


def group(name,pairs):
    both=[(x,y) for x,y in pairs if x['completed'] and y['completed']]
    row=dict(group=name,total=len(pairs),both=len(both))
    for j,label in enumerate(('a','b')):
        for k in ('completed','usable'):
            row[label+'_'+k]=sum(p[j][k] for p in pairs)
        for k in ('final','ms','moves'):
            row[label+'_'+k]=round(median(float(p[j][k]) for p in both),6) if both else ''
        row[label+'_lower']=sum(float(p[j]['final'])<float(p[1-j]['final']) for p in both)
    return row


def detector_limits(out):
    """Profile 7, series 2, steady antenna bridge only. No CPU or relay activity."""
    from power_pickoff import sample
    from plant import gamma
    from antenna_detector import stimulus, ratio
    from efhw_points import PKG
    rows=[]
    for watts in (5,4.6):
        raw=sample(PKG.name,watts,False)[0]
        cases=[]
        for _,_,_,_,z in points():
            a,b=stimulus('standard',2,0,raw,gamma(z),raw)
            x,y=[round(v*112/52) for v in (a,b)]
            code=ratio('standard',2,0,x,y,x)
            cases.append((swr(z),code))
        rows.append(dict(watts=watts,forward=raw,points=len(cases),
                         high=sum(v>=3.5 for v,c in cases),
                         high_below_gate=sum(v>=3.5 and c<350 for v,c in cases),
                         low_at_gate=sum(v<3.5 and c>=350 for v,c in cases),
                         max_below_gate=round(max(v for v,c in cases if c<350),5)))
    write(out/'quantization.csv',rows)


def tests(src,out):
    detector_limits(out)
    sweep=Sweep(SWEEP)
    samples={f:z for _,m,_,f,z in points() if m==40}
    data={}
    for path in sorted((src/'tests').glob('*.csv')):
        for r in read(path):
            k=int(r['khz'])
            mode=r['mode']
            key=(mode,int(r['seed']),k)
            assert key not in data
            z=samples[k] if k in samples else sweep.impedance(k)
            verify(r,z)
            data[key]=r
    assert len(data)==255,Counter(k[0] for k in data)
    assert Counter(k[0] for k in data)==dict(release=81,fine=81,adaptive=24,fixed=24,**{k:9 for k in CURVES})
    cases=[]
    for a,b,label in [('release','fine','trim'),('fixed','adaptive','power')]:
        pairs=[(r,data[b,s,f]) for (m,s,f),r in data.items() if m==a]
        cases.append(group(label,pairs))
        for f in sorted({int(x['khz']) for x,y in pairs}):
            cases.append(group(f'{label}-{f}',[(x,y) for x,y in pairs if int(x['khz'])==f]))
    write(out/'experiments.csv',list(data.values()))
    write(out/'controls.csv',cases)
    print(cases[0],next(x for x in cases if x['group']=='power'))
    for mode in CURVES:
        v=[r for (m,s,f),r in data.items() if m==mode]
        assert len(v)==9
        print(mode,Counter(r['state'] for r in v),sum(r['usable'] for r in v))
    return data


def matrix(src,out,controls):
    loads={f:(m,k,z) for _,m,k,f,z in points()}
    assert len(loads)==660
    data={}
    for path in sorted((src/'points').glob('*.csv')):
        for r in read(path):
            t=r['engine']
            f=int(r['khz'])
            assert (t,f) not in data
            m,k,z=loads[f]
            assert int(r['band_m'])==m and abs(float(r['MHz'])*1000-k)<1e-7
            assert complex(float(r['R']),float(r['X']))==z
            r['MHz']=f"{k/1000:.4f}"
            r['moves']=r.pop('transitions')
            verify(r,z)
            data[t,f]=r
    assert set(data)=={(t,f) for t in ("auto","stock") for f in loads}
    for k,r in data.items():
        mode,f=k
        if mode=='auto' and r['band_m']=='40':
            other=controls['release',1,f]
            assert all(other[name]==r[name] for name in ('state','ms','final','moves','L','C','side')), (r,other)
    write(out/'points.csv',[data[t,f] for f in sorted(loads) for t in ('stock','auto')])
    pairs=[(data['stock',f],data['auto',f]) for f in sorted(loads)]
    summary=[group(str(m),[p for p in pairs if p[0]['band_m']==str(m)]) for m in sorted(
        set(v[0] for v in loads.values()),reverse=True)]
    summary.append(group('HF',[p for p in pairs if p[0]['band_m']!='6']))
    summary.append(group('all',pairs))
    write(out/'bands.csv',summary)
    for mode in ('stock','auto'):
        print(mode,Counter((r['outcome'],r['state']) for (t,f),r in data.items() if t==mode))
    print(summary[-1])


if __name__=='__main__':
    folder,out=map(Path,sys.argv[1:3])
    out.mkdir(exist_ok=True,parents=True)
    controls=tests(folder,out)
    if '--tests-only' not in sys.argv:
        matrix(folder,out,controls)

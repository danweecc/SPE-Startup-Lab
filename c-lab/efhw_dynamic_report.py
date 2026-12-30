"""Verify dynamic matrix, paired results and independent noise checks."""
import json
import sys
from collections import Counter
from pathlib import Path

from efhw_bridge_report import read, write, summarize, network, swr
from efhw_bench import BANDS, ROOT, SWEEP, Sweep, stock_catalog, FIELDS

FREQS = sorted([*BANDS,7025])
SW = Sweep(SWEEP)
NAMES = {s['id']:s['name'] for s in stock_catalog()}


def verify(row):
    i, k = int(row['id']), int(row['khz'])
    assert NAMES[i] == row['build'] and k in FREQS
    z = SW.impedance(k)
    assert [float(row[key]) for key in ('R','X','bare')] == [
        round(z.real,5),round(z.imag,5),round(swr(z),4)]
    auto = row['engine']=='cpu1'
    completed = (row['state'],row['outcome']) == (('0','saved') if auto else ('9','state-exit'))
    if completed:
        lc = [int(row[t]) for t in ('L','C','side')]
        assert abs(swr(network(k,z,*lc))-float(row['final'])) < .00006, row
    elif auto:
        assert int(row['writes'])==0, row
    row.update(completed=int(completed),usable=int(completed and float(row['final'])<=1.50))
    return row


def key(r):
    return int(r['id']),int(r['khz']),r['engine']


def report(folder, out):
    assert len(SW.freq)==5001 and not SW.invalid and set(NAMES)==set(range(38))
    out.mkdir(exist_ok=True,parents=True)
    runs={}
    for mode in ('stock','cpu1'):
        prefix='stock-web' if mode=='stock' else mode
        for i in range(38 if mode=='stock' else 37):
            rows=read(folder/f'{prefix}-{i:02d}.csv')
            assert sorted(int(r['khz']) for r in rows)==FREQS, (i,mode,len(rows))
            for r in rows:
                assert key(r)==(i,int(r['khz']),mode)
                runs[key(r)]=verify(r)
    assert len(runs)==975
    assert all(r["outcome"] not in ("limit","cancelled") for r in runs.values())
    assert len([r for r in runs.values() if r["outcome"]=="route-unverified"])==1
    write(out/'runs.csv',list(runs.values()))
    radio=[verify(r) for r in read(folder/'radio.csv')]
    assert sorted(key(r) for r in radio)==[(i,7025,'stock') for i in range(38)]
    write(out/'radio.csv',radio)
    print('15 W',Counter((r['state'],r['usable']) for r in radio))
    write(out/'radio_effect.csv',[summarize('7025','5W','15W',[
        (runs[int(r['id']),7025,'stock'],r) for r in radio])])
    old={key(r):r for r in read(ROOT/'hardware/efhw-cpu1/runs.csv')
         if r['engine'] in ('stock','cpu1')}
    assert len(old)==900
    def compare(label, ids, freqs, rows=runs):
        return summarize(label,'stock','cpu1',[(rows[i,f,'stock'],rows[i,f,'cpu1'])
                                               for i in ids for f in freqs])
    ids=range(37)
    summary=[compare(f,ids,[f]) for f in FREQS]
    summary.extend([compare('original12',ids,BANDS),compare('all13',ids,FREQS),
                    compare('baseline12',ids,BANDS,old)])
    write(out/'summary.csv',summary)
    write(out/'profiles.csv',[compare(NAMES[i],[i],FREQS) for i in ids])
    shifts=[]
    for mode in ('stock','cpu1'):
        for f in sorted(BANDS)+['all12']:
            shifts.append(summarize(f,mode+'_old',mode+'_new',[
                (v,runs[k]) for k,v in old.items() if k[2]==mode and (k[1]==f or f=='all12')]))
    write(out/'effects.csv',shifts)
    checks=[]
    for path in sorted((folder/'checks').glob('*.csv')):
        for r in read(path):
            verify(r)
            checks.append(r)
            i,f,e=key(r)
            if e=='combined' and r['seed']=='1':
                assert all(r[t]==runs[i,f,'stock'][t] for t in FIELDS if t!='engine'), r
    assert len(checks)==142,len(checks)
    assert len({(*key(r),r['seed']) for r in checks})==len(checks)
    write(out/'checks.csv',checks)
    seeds=[compare(1,[7],FREQS)]
    for s in range(2,6):
        subset={(7,int(r['khz']),'stock' if r['engine']=='combined' else 'cpu1'):r
                for r in checks if int(r['seed'])==s}
        seeds.append(compare(s,[7],FREQS,subset))
    write(out/'seeds.csv',seeds)
    for mode in ('stock','cpu1'):
        rows=[r for r in runs.values() if r['engine']==mode]
        print(mode,len(rows),Counter((r['outcome'],r['state']) for r in rows),sum(r['usable'] for r in rows))
    for r in summary[-3:]:
        print(r)
    data={'current':list(runs.values()),'old':list(old.values()),'radio':radio}
    template=Path(__file__).with_name('efhw_dynamic.html').read_text(encoding='utf-8-sig')
    (out/'index.html').write_text(template.replace('__DATA__',json.dumps(data,separators=(',',':'))),encoding='utf-8')


if __name__=='__main__':
    report(Path(sys.argv[1]),Path(sys.argv[2]))

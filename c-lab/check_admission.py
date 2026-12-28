"""Check the archived experiments and reconstruct stock 5 W detector decisions."""
import csv
from collections import Counter
from pathlib import Path
from antenna_detector import ratio, stimulus
from plant import counts, gamma

ROOT=Path('../hardware/admission-study')


def read(path):
    with (ROOT/(path+'.csv')).open() as f:
        return list(csv.DictReader(f))


def summary():
    gates=read('series')
    assert len({(x['id'],x['identity'],x['operate']) for x in gates})==len(gates)==198
    defaults={x['build']:x['identity'] for x in read('identities') if x['default']=='1'}
    lookup={x['file']:x for x in gates if x['operate']=='0' and x['identity']==defaults[x['file']]}
    assert len(lookup)==37
    for x in gates:
        assert int(x['below'])<int(x['limit'])<=int(x['above'])
        assert (x['limit']=='500')==bool(x['gate_byte'] and x['gate_byte'] in x['gate_500'].split('/'))
    live=read('live')
    assert len(live)==15
    for row in live:
        x=next(x for x in gates if x['file']==row['build'] and x['identity']==row['identity'])
        if x['limit']=='500':
            assert row['state']=='9' and int(row['transitions'])>0
        else:
            assert row['state']=='12' and row['transitions']=='0'
    rows=[]
    comparison=read('../tr0003-study/comparison')
    assert len(comparison)==3348
    for row in comparison:
        x=lookup[row['build']]
        z=complex(float(row['R']),float(row['X']))
        f,_=counts(z,5)
        model,series=x['model'],int(x['series'])
        a,b=stimulus(model,series,False,f,gamma(z),f)
        value=ratio(model,series,False,a,b,f)
        admit=0<value<int(x['limit'])
        if admit!=(row['stock']=='completed') or 3.5<=float(row['bare'])<5 and (
                x['limit']=='350' and admit or x['limit']=='500' and not admit):
            rows.append((x['id'],row['khz'],row['bare'],a,b,value,x['limit'],admit,row['stock']))
    assert len(rows)==15 and all(x[-2]==(x[-1]=='completed') for x in rows)
    print('Inspect boundary or discordant rows',len(rows),rows[:3])
    with (ROOT/'exceptions.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('profile khz bare AN2 AN3 reconstructed limit admit stock'.split())
        w.writerows(rows)
    trim=read('trim')
    focus=[x for x in trim if x['khz'] in ('14282','21126')]
    assert len({(x['profile'],x['khz']) for x in focus})==74
    assert all(x['stock']==x['final'] for x in focus)
    assert len(trim)==194 and all(x['result']=='saved' and float(x['final'])<=float(x['previous']) for x in trim)
    dense=read('dense')
    assert len({(r['profile'],r['khz']) for r in dense})==135
    for r in dense:
        gap=5100<=int(r['khz'])<=5124
        assert r['freq1']==r['khz'] and r['band1']==('2' if gap else '10')
        if gap:
            assert r['band2']==r['band3']=='2'
    cache=read('cache')
    assert len(cache)==45
    for x in cache:
        blocked='5130' if x['increment_offset']=='2' else '5118'
        assert x['reported']==x['khz'] and x['band']==('2' if x['khz']==blocked else '10')
    resets=read('restart')
    assert len({(x['profile'],x['reset']) for x in resets})==74
    assert all(x['cold_contacts']==x['cold_fault1']==x['cold_fault2']=='0' for x in resets)
    print(Counter((x['reset'],x['held'],x['released']) for x in resets))
    tests=read('confidence')
    assert len(tests)==45
    for x in tests:
        assert x['overlap']=='0'
        if x['case']=='changed-load':
            assert int(x['max_delta'])>500 and x['commits']=='0'
        if x['case'] in ('normal','noise'):
            assert x['commits']=='1'


if __name__=='__main__':
    summary()

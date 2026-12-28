"""Validate offline recovery and ATU evidence. Run from c-lab with assertions."""
from collections import Counter
from pathlib import Path
import csv


def read(name):
    with (Path('../hardware/recovery-study')/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))


def verify():
    cases={(str(i),str(cpu)) for i in range(37) for cpu in (1,2)}
    for name in ('paired','keyed'):
        rows=read(name)
        assert len(rows)==74 and {(r['profile'],r['reset']) for r in rows}==cases
        for r in rows:
            assert r['original']==r['restored']=='73' and r['verified_state']=='4'
            assert r['held']=='1' and r['released']==r['cold_contacts']=='0'
            assert r['fault1']!='0' and r['fault2']!='0' and r['coils']=='53'
            assert r['cold_fault1']==r['cold_fault2']=='0'
        print(name,Counter((r['reset'],r['inhibit_ms']) for r in rows))
    negative=read('negative')
    assert len({(x['cpu'],x['case']) for x in negative})==12
    for x in negative:
        if x['case'] in ('rf','lost'):
            assert x['contacts']=='1' and x['queries']=='0'
    radios=read('radios')
    assert len({(x['cpu'],x['input'],x['radio']) for x in radios})==16
    assert all(x['state']=='4' for x in radios)
    boot=read('boot')
    assert len(boot)==200
    for x in boot:
        assert x['requested']==x['reported'] and x['stored_band']==x['initial_band']==x['band']
        assert x['stored_index']==x['initial_index']==x['index']
        assert int(x['active'])+1==int(x['input'])
    assert sum(x['expected']!=x['band'] for x in boot)==100
    stock=read('stock')
    assert len(stock)==37 and sum(x['state']=='9' for x in stock)==17
    for x in stock:
        if x['state']=='9':
            assert x['writes']==x['changed']=='3' and x['bare']==x['final']
        else:
            assert x['writes']=='0' and x['state']=='12'
    retune=read('retune')
    assert len(retune)==30
    for x in retune:
        assert x['loaded_L']==x['L'] and x['loaded_C']==x['C']
        if x['loss_ms'] or x['state']=='12':
            assert x['writes']==x['changed']=='0'
        else:
            assert x['state']=='9' and x['writes']=='3'
    sweep=read('sweep')
    keys={(x['id'],x['khz']) for x in sweep}
    assert len(keys)==len(sweep)==3348
    assert keys=={(x['profile'],x['khz']) for x in read('../tr0003-study/comparison')}
    for x in sweep:
        if x['outcome']=='saved':
            assert x['fault']=='0' and float(x['swr'])<=1.5
        else:
            assert x['writes']=='0' and x['outcome'] in ('cancelled','fault','no-search')
    print('Sweep',Counter((x['outcome'],x['fault']) for x in sweep))
    print('Recall',Counter((x['recalled'],x['status']) for x in sweep if x['recalled']))
    controls=read('control')
    affected={(x['id'],x['khz'],x['sigma']) for x in sweep if x['outcome'] in ('no-search','cancelled')}
    assert len(controls)==106 and {(x['id'],x['khz'],x['sigma']) for x in controls}==affected
    assert all(x['ppm']=='0' for x in controls)
    assert Counter(r['outcome'] for r in controls)=={'fault':19,'saved':87}
    edge=read('edge')
    assert len(edge)==12
    for x in edge:
        assert (x['recalled']=='1')==(x['saved_address']==x['restart_address'])


if __name__=='__main__':
    verify()

"""Verify public numerical evidence without loading a vendor application."""
import csv
from collections import Counter
from pathlib import Path

ROOT=Path(__file__).resolve().parent.parent/'hardware'
DATA=ROOT/'stability-study'


def rows(name):
    with (DATA/(name+'.csv')).open() as f:
        return list(csv.DictReader(f))


def index(name):
    data=rows(name)
    result={(int(r['id']),int(r['khz'])):r for r in data}
    assert len(result)==len(data)
    return result


def check():
    before=index('before')
    controls=index('../recovery-study/control')
    final=index('final')
    assert before.keys()==controls.keys() and len(before)==106
    assert Counter(r['outcome'] for r in before.values())=={'cancelled':47,'no-search':59}
    assert len({i for i,f in before})==36
    assert len(final)==444 and set(final)=={(i,f) for i in range(37) for _,f in before}
    assert all(r['ppm']=='-50' for r in [*before.values(),*final.values()])
    for key,r in controls.items():
        assert r['ppm']=='0'
        assert dict(r,ppm='-50')==final[key],key
    for (i,f),r in final.items():
        if f in (21300,21474):
            assert (r['fault'],r['outcome'],r['writes'])==('8','fault','0')
        else:
            assert r['outcome']=='saved' and r['fault']=='0'
    def matrix(name,key,cases):
        data=rows(name)
        assert len(data)==37*len(cases)
        assert {(int(r['id']),r[key]) for r in data}=={(i,c) for i in range(37) for c in cases}
        return data
    edge=matrix('edge','ppm',['-50','0','50'])
    assert all(r['writes']=='0' and r['recalled']=='1' for r in edge)
    assert sum(r['pulses']=='0' for r in edge)==14
    for r in matrix('cat','scenario',['blackout','blackout-edit','blackout-both']):
        assert r['audit']==('5' if r['scenario']=='blackout-edit' else '4')
        assert r['contacts']=='0' and int(r['fault1']) and int(r['fault2'])
    for r in matrix('events','case','7100 0 14051 ramp switch tx tune write shutdown'.split()):
        case=r['case']
        assert r['contacts']==('1' if case in ('switch','tx') else '0')
        if case in ('switch','tx'):
            assert r['initial_contacts']==('1' if case=='switch' else '3')
        if case=='write':
            assert 1<=int(r['offset_half_ms_or_torn_bytes'])<=63
        else:
            assert float(r['cancel_ms_or_last_unsafe_ms'])<=30
    assert len(rows('negative'))==12 and len(rows('radios'))==16
    rescue=rows('rescue')
    assert len(rescue)==111 and all(float(r['refined'])<1.12 for r in rescue)
    print('PASS: 106 controls, 444 sweep, 111 recall, 111 CAT, 333 events, 28 single resets, 111 scalar trials')


if __name__=='__main__':
    check()

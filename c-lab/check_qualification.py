"""Check recorded AUTO qualification evidence using only the Python standard library."""
import csv
from pathlib import Path
import sys


def check(root):
    if not __debug__: raise RuntimeError("Run without -O")
    def rows(stem):
        with (root/(stem+'.csv')).open(encoding='utf-8') as f:
            return list(csv.DictReader(f))
    def matrix(stem,field='id',key=None,variants=('',)):
        data=rows(stem)
        actual=[(int(r[field]),r[key] if key else '') for r in data]
        assert len(actual)==len(set(actual)) and set(actual)=={
            (i,v) for i in range(37) for v in variants},stem
        return data
    boards=matrix('profiles','index')
    assert len({r['name'] for r in boards})==37
    revisions=rows('revision')
    assert len(revisions)==len({(r['id'],r['identity']) for r in revisions})==99
    assert {int(r['id']) for r in revisions}==set(range(37))
    assert all(r['mode']=='1' for r in revisions)
    assert [(r['id'],r['identity']) for r in revisions
            if r['compiled_limit']!=r['original_limit']]==[('5','23')]
    assert all(not r['differences'] and all(
        r[k]==r['auto_'+k[6:]] for k in r if k.startswith('watch_'))
        for r in matrix('parity',key='stage',variants=('boot','band','input')))
    private=rows('private')
    assert len(private)==148 and {(int(r['id']),r['mode'],r['cpu']) for r in private}=={
        (i,m,c) for i in range(37) for m in ('WATCH','AUTO') for c in ('1','2')}
    assert all(r['reads']==r['writes']=='0' for r in private if r['mode']=='AUTO')
    assert all(r['commits']=='3' and r['contacts_open']=='1' and r['recovered']=='2'
               for r in matrix('menu'))
    assert all(r['cat1_khz']=='7100' and r['cat2_khz']=='14050' for r in matrix('cat'))
    assert all(r['audit']=='4' for r in matrix('radio',key='input',variants=('1','2')))
    assert all(r['cpu1_feeds']==r['cpu2_feeds'] and r['trip'].endswith('/0/1/3')
               for r in matrix('key',key='side',variants=('1','2')))
    for r in matrix('loss',key='case',variants=('notice','ack','all')):
        assert int(r['drops']) and int(r['fault1']) and float(r['fault_ms'])<=40
    assert all(r['contacts']=='0' for r in matrix('event',key='case',variants=('shutdown','write')))
    assert all(r['overruns']==r['host_visits']=='0' and int(r['flips'])>=2 for r in matrix('lcd'))
    assert all(r['overlap']=='0' and float(r['final_swr'])<1.2 and r['no_rewrite']=='1'
               for r in matrix('tune'))
    assert all(r['overlap']==r['fault']=='0' and r['saves']=='1' for r in matrix('analog'))
    assert all(float(r['target_dV'])>float(r['standby_50ms_dV'])>0 for r in matrix('supply'))
    assert all(int(r['cold_frames'])>0 for r in matrix('cold'))
    if (root/'cpu2.csv').exists():
        for row in matrix('cpu2'):
            i=int(row['id'])
            board=boards[i]
            big=board['fan']=='shared'
            assert row['build']==board['name']
            assert row['scan']==('0x13f' if big else '0x107')
            assert row['OC1']==str(int(board['fan']!='OC2'))
            assert row['OC2']==str(int(not big))
            assert row['RA14']==('trip' if big else 'ignored') and row['RA15']=='ignored'
            assert int(row['aux_trips'])==3*big and int(row['module_trip'])==big
        assert all(r['overlap']==r['overruns']=='0' and int(r['pulses'])>0
                   for r in matrix('full_tune'))
        for r in matrix('keyed_alarm'):
            assert r['source']==('RA14' if boards[int(r['id'])]['fan']=='shared' else 'tach')
            assert 0<float(r['inhibit_ms'])<=float(r['rf1_ms'])<=350
            kin=float(r['kin_after_release_ms'])
            assert r['held_contacts']=='3' and kin>=30
            assert kin+14<=float(r['kout_after_release_ms'])<=80
        assert all(r['vector1']==r['vector2']=='0xbfc00000' and
                   int(r['feeds1']) and int(r['feeds2'])
                   for r in matrix('entry',key='fill',variants=('0x55','0xaa','0xff')))
        assert all(r['cat_khz']=='14050' and int(r['telemetry_frames'])>=1
                   and float(r['fault_upper_ms'])<=1 and r['overruns']=='0'
                   and int(r['persisted_bytes'])==262144 for r in matrix('full'))
        if (root/'fields.csv').exists():
            assert all(int(r['bad_rate_rejected'])==2*int(r['radios_per_input']) and
                       int(r['cat_cases']) and int(r['set_cases']) for r in matrix('fields'))
        if (root/'prefix.csv').exists():
            assert all(int(r['cuts'])==65*int(r['writes']) and int(r['repeats'])
                       for r in matrix('prefix'))
    print('PASS: 37 profiles, 99 identity fixtures, WATCH/AUTO parity, menus, RF, LCD and recovery')


if __name__=='__main__':
    check(Path(sys.argv[1]) if len(sys.argv)>1 else
          Path(__file__).resolve().parents[1]/'hardware/auto-qualified')

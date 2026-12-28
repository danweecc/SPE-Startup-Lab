"""Check that phase-study tables contain complete, comparable trials."""
import csv
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]/'hardware'/'phase-study'


def rows(name):
    with (ROOT/(name+'.csv')).open(encoding='utf8') as f:
        return list(csv.DictReader(f))


def matrix(name,offsets):
    data=rows(name)
    index={(int(x['id']),int(x['ppm1'])):x for x in data}
    assert len(index)==len(data)
    assert set(index)=={(i,s) for i in range(37) for s in offsets}
    return index


def verify():
    stock=matrix('stock',(0,-30,30))
    old=matrix('auto',(-30,30))
    new=matrix('paced',(-30,30))
    for (i,s),r in stock.items():
        assert r['enabled']=='18000' and r['max_gap_ms']=='0.5'
        assert not any(int(r[k]) for k in ('disabled','unread','master_multiple','slave_empty','slave_multiple'))
        assert abs(int(r['relative_count'])-s*2*36*11.997)<1
    for (i,s),r in new.items():
        a=old[i,s]
        assert a['build']==r['build']==stock[i,s]['build']
        assert (int(a['idle']),int(a['full1']))==((1,1) if s>0 else (2,0))
        assert not any(int(r[k]) for k in ('idle','full1','full2'))
        for b in (a,r):
            assert int(b['slip_ticks'])==648*s
            assert b['frames']==b['spi_isr'] and int(b['frames'])>=18390
            assert b['commits']=='1' and int(b['lab_bytes'])>0 and int(b['flips'])>0
            for k in 'fault_ms fault1 fault2 overflow1 overflow2 cat_miss uart_overrun lcd_overrun sat1 sat2'.split():
                assert int(b[k])==0,(i,s,k)
    pads=rows('mapped')
    keys={(int(r['id']),int(r['cpu']),int(r['pin'])) for r in pads}
    assert len(pads)==7400 and keys=={(i,c,n) for i in range(37) for c in (1,2) for n in range(1,101)}
    prof=rows('nested')
    assert len(prof)==37 and {int(r['id']) for r in prof}==set(range(37))
    for r in prof:
        assert int(r['depth'])>=2 and r['single_fault1']=='0' and int(r['fault1'])&8
        assert int(r['pages']) and int(r['entry_instructions'])<=int(r['ack_instructions'])
    rails=rows('rails')
    assert len(rails)==10 and {(int(r['id']),int(r['side'])) for r in rails}=={(i,s) for i in (4,6,7,8,25) for s in (1,2)}
    assert all(r['ee_equal']=='1' and r['contacts']=='0' and r['locks']=='4' for r in rails)
    mixed=rows('mixed')
    assert {int(r['id']) for r in mixed}=={4,6,7,8,25}
    assert all(int(r['cycles'])==4 and int(r['commits'])==5 for r in mixed)
    print('Verified',len(stock),'stock runs,',len(new),'paired comparisons,',len(pads),'pins,',
          len(prof),'nested interrupt trials,',len(rails),'rail trials and',len(mixed),'mixed workloads')


if __name__=='__main__':
    if not __debug__:raise RuntimeError('Run with assertions enabled')
    verify()

"""Offline evidence checks and pin-by-pin coverage. Python standard library only."""
from collections import Counter
from pathlib import Path
import csv,sys


def check(root):
    if not __debug__: raise ValueError('Assertions required')
    ids=set(range(37))
    def read(name):
        with (root/(name+'.csv')).open(encoding='utf8') as f:
            return list(csv.DictReader(f))
    def matrix(rows,keys,expected):
        keys=[tuple(row[k] for k in keys.split()) for row in rows]
        assert len(keys)==len(set(keys)) and set(keys)==expected
    pairs={(str(i),c) for i in ids for c in ('1','2')}
    clock=read('clock')
    matrix(clock,'id cpu source',{(*p,s) for p in pairs for s in ('stock','auto')})
    for r in clock:
        assert (r['mask'],r['value'],r['ebase'])==('0x180000','0x80000','0x9d000000')
        assert int(r['syskey_writes'])==(20 if r['source']=='stock' else 0)
    regs=read('registers')
    index={(r['id'],r['cpu'],r['register']):r for r in regs}
    assert len(index)==len(regs)
    priority=[r for r in read('priority') if r['vector']=='0']
    matrix(priority,'id cpu',pairs)
    assert all(r['auto']=='3.0' and r['stock']==('7.0' if r['cpu']=='1' else '2.0') for r in priority)
    for i in ids:
        row=index[str(i),'1','ODCD']
        assert row['stock_value']=='0x3c00' and row['auto_mask']=='0x0'
    def direction(row,side,bit):
        if not int(row[side+'_mask'],16)&bit:return '-'
        return 'I' if int(row[side+'_value'],16)&bit else 'O'
    with (root/'pins.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['cpu','pin','stock_in','stock_out','auto_in','auto_out','opposite','missing_in','missing_out'])
        for cpu in '12':
            for port in 'ABCDEFG':
                for bit in range(16):
                    states=Counter()
                    for i in ids:
                        row=index[str(i),cpu,'TRIS'+port]
                        states[''.join(direction(row,s,1<<bit) for s in ('stock','auto'))]+=1
                    if states['--']==37:continue
                    opposite=states['IO']+states['OI']
                    assert not opposite
                    w.writerow([cpu,'R'+port+str(bit),*[sum(v for k,v in states.items() if k[j]==c)
                                                       for j in (0,1) for c in 'IO'],
                                opposite,states['I-'],states['O-']])
    lcd=read('lcd')
    matrix(lcd,'id phase',{(str(i),phase) for i in ids for phase in ('boot','change')})
    assert all(int(x['reads']) and int(x['lcd_pump']) for x in lcd)
    radio=read('radio')
    assert len(radio)==473 and len({tuple(x.values()) for x in radio})==419
    for x in radio:
        skipped=x['radio'] in ('KENWOOD','YAESU') and int(x['target'])<5
        assert x['audit']==('0' if skipped else '5' if x['scenario']=='edit' else '4')
    for family in ('KENWOOD','YAESU','FLEX-RADIO','ICOM'):
        sides={(x['profile'],x['input']) for x in radio if x['radio']==family}
        assert sides==pairs if family!='ICOM' else len(sides)==36
    receivers=read('receivers')
    assert len(receivers)==1988 and len({(r['id'],r['row'],r['input']) for r in receivers})==1988
    assert Counter(r['result'] for r in receivers)=={'match':1828,'nonserial':160}
    assert all(r['requested_khz']==r['observed_khz'] for r in receivers if r['requested_khz'])
    for kind in ('full','full_tune','lcd'):
        proof=read('proof-'+kind)
        matrix(proof,'id',{(str(i),) for i in ids})
        assert all(r['overruns']=='0' for r in proof)
        if kind=='full':
            assert all(r['cat_khz']=='14050' and float(r['fault_upper_ms'])<=.5 for r in proof)
        if kind=='full_tune':
            assert all(r['overlap']=='0' and int(r['pulses'])>0 for r in proof)
        if kind=='lcd':
            for r in proof:
                assert [float(x['ms']) for x in lcd if x['id']==r['id']]==[float(r[k]) for k in ('first_ms','next_ms')]
    entry=read('proof-entry')
    matrix(entry,'id fill',{(str(i),v) for i in ids for v in ('0x55','0xaa','0xff')})
    thermal=read('thermal')
    matrix(thermal,'id',{(str(i),) for i in ids})
    assert all(int(x['cpu2_fault'])&4 and int(x['commits'])==3 and int(x['flips'])>0 and
               int(x['cycles'])==2 and int(x['pulses'])>0 for x in thermal)
    print('PASS',len(clock),'clock records,',len(regs),'register comparisons,',
          len(radio),'radio cases,',sum(float(x['ms']) for x in thermal)/1000,'combined simulated seconds')


if __name__=='__main__':
    check(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).resolve().parents[1]/'hardware/init-study')

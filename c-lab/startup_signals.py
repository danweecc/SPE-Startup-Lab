"""Join stock signal traces with fresh AUTO/stock initialization evidence."""
import csv,math
from pathlib import Path
from analog_rf import adc

H=Path(__file__).resolve().parents[1]/'hardware'
out=H/'headroom-study'


def rows(name):
    with (H/(name+'.csv')).open(encoding='utf-8-sig') as f:
        return list(csv.DictReader(f))


def audit():
    profiles=rows('auto-integrated/profiles')
    ports=rows('port-study/port-sites')
    vectors=rows('port-study/vectors')
    levels=rows('adc-survey')
    fault=rows('reset-study/pin-gates')
    parity=rows('port-study/parity')
    boot=rows('headroom-study/peripherals')
    assert len(boot)==74 and len(profiles)==37
    with (out/'signals.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id build model cpu1_port_masks cpu2_port_masks int3_or_int4 stock_an4_max_gap_ms drive_fault_ms drive_rf1_ms pin_swr_rf1_ms parity_exceptions cpu1_stock_only_controls cpu2_stock_only_controls'.split())
        for p in profiles:
            i,name=p['index'],p['name']
            def select(data):
                return [r for r in data if r['build']==name]
            def pins(cpu):
                return ' | '.join(sorted({r['extracted_bits'] for r in select(ports) if r['cpu']==cpu}))
            def gaps(cpu):
                r,=[x for x in select(boot) if x['cpu']==cpu]
                return ' '.join(k for k in r['stock_only_bits'].split() if k.endswith(('MODE','CON')) and k not in ('INTCON','WDTCON'))
            t,=select(fault)
            adc4,=[r for r in select(levels) if r['side']=='M' and r['stage']=='tx' and r['AN']=='4']
            errors=' '.join(x['input'] for x in select(parity) if x['outcome_diff']=='1')
            ext=sum(r['cpu']=='M' and r['vector'] in ('15','19') for r in select(vectors))
            w.writerow([i,name,p['model'],pins('M'),pins('P'),ext,adc4['max_ms'],t['drive_fault_ms'],
                        t['drive_rf1_ms'],t['swr_pin_rf1_ms'],errors,gaps('1'),gaps('2')])


def decay():
    # Isolated RC response only. No assumed logic threshold, gain or safe RF level.
    tau=(22100+90900*33000/(90900+33000))*1e-6
    with (out/'decay.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('node tau_ms elapsed_ms fraction illustrative_10W_counts'.split())
        for node,ms in [('early',tau),('peak',220)]:
            for dt in (0,.05,.1,.25,.5,1,2,3,10,80,220,1000,1500):
                frac=math.exp(-dt/ms)
                w.writerow([node,round(ms,6),dt,f'{frac:.6g}',adc(1.5*math.sqrt(.2)*frac)])


if __name__=='__main__':
    audit()
    decay()

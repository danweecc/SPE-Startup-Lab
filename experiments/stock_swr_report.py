"""Summarise deterministic stock_swr runs. Paths are the three trace folders."""
from pathlib import Path
import re, sys, csv, statistics
ROOT=Path(__file__).resolve().parents[1]

def summarize(folder, name, case):
    with (folder/(name+'-'+case+'.csv')).open() as f:
        rows=list(csv.DictReader(f))
    assert len(rows)==200
    active=[r for r in rows if 0<int(r['state'])<9 and int(r['AN0'])]
    def digits(r):
        v=re.search(r'([0-9]+)\.(\d\d)~',r['lcd'])
        return int(v[1])*100+int(v[2]) if v else None
    data=[r for r in active if digits(r) is not None]
    assert data,(name,case)
    vals=[digits(r) for r in data]
    good=[r for r in data if int(r['fast'])]
    assert good,(name,case)
    result=[len(active),len(set(r['network'] for r in active)),len(set(r['AN1'] for r in active)),
            len(set(r['fast'] for r in good)),len(set(vals)),min(vals),max(vals),len(data),
            sum(digits(r)==int(r['main']) for r in data),
            sum(digits(r)==int(r['fast']) for r in data),
            round(statistics.median(abs(digits(r)/100-float(r['network'])) for r in data),4)]
    return result

if __name__=='__main__':
    folders=list(map(Path,sys.argv[1:4]))
    logs=[Path(str(f)+'.log').read_text(encoding='utf-8-sig').splitlines() for f in folders]
    assert all(len(x)==76 for x in logs)
    out=ROOT/'hardware/stock-swr'
    out.mkdir(exist_ok=True)
    fields="active network_codes AN1_codes fast_values lcd_values lcd_min lcd_max readable main_equal fast_equal median_abs_gap".split()
    with (out/'comparison.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['build','load','fast_ram','meter_ram','adc_call']+[key+'_'+field for key in ('instant','contacts','trim') for field in fields])
        for entries in zip(*logs):
            keys=[entry.split()[:5] for entry in entries]
            assert keys[0]==keys[1]==keys[2]
            name,case=keys[0][:2]
            w.writerow(keys[0]+sum([summarize(folder,name,case) for folder in folders],[]))
            if name=='08_06_26_A_V3.pk2':
                for folder,mode in zip(folders,('instant','contacts','trim')):
                    p=folder/(name+'-'+case+'.csv')
                    (out/(mode+'-'+case+'.csv')).write_bytes(p.read_bytes())

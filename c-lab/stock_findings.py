"""Summarize reproduced stock behavior without merging hardware identities."""
from collections import Counter
from pathlib import Path
import csv

H=Path(__file__).resolve().parents[1]/'hardware'


def read(path):
    with (H/path).open(encoding='utf-8-sig') as f:return list(csv.DictReader(f))


def selected(path):
    return Counter(r['build'] for r in read('rf-study/'+path+'.csv') if r['inhibit']=='1')


def main():
    runs=read('save-study/bounded.csv')
    high={r['build']:r for r in read('save-study/alias.csv')}
    models={r['build']:r['model'] for r in read('headroom-study/signals.csv')}
    exposure={r['build'] for r in read('rf-study/exposure.csv')}
    ptt=selected('peersweep')
    fine=selected('zoompeer')
    assert len(runs)==len(high)==len(models)==37
    assert sum(ptt.values())==124 and len(ptt)==31
    with (H/'save-study/stock.csv').open('w',newline='') as f:
        out=csv.writer(f,lineterminator='\n')
        out.writerow('model build off_low_tags extra_high_tags ptt_wrong_of_102 ptt_wrong_of_4_zoom contact_study'.split())
        for row in sorted(runs,key=lambda r:(models[r['build']],r['build'][6:8],r['build'][3:5],r['build'])):
            name=row['build']
            low=row['changed_after_off']
            extra=set(high[name]['changed_after_off'].split())-set(low.split())
            out.writerow([models[name],name,low,' '.join(sorted(extra)),ptt[name],fine[name],int(name in exposure)])


if __name__=='__main__':main()

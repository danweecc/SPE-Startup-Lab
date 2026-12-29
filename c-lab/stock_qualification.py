"""Join held-detector edges to an independent CAT inhibit replay by build."""
import csv
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]/'hardware'


def edges(path):
    out={}
    with path.open() as f:
        for r in csv.DictReader(f):
            if r['case']!='held':
                continue
            target=r['target']
            event={'7160':'L','14060':'filter'}.get(target)
            if event in r['event'].split('+'):
                out.setdefault((r['build'],target),r)
    return out


def report(source,dest):
    found=edges(source)
    reference=edges(ROOT/'rf-study/gate.csv')
    assert found==reference and len(found)==73
    with (ROOT/'inhibit-study/summary.csv').open() as f:
        inhibit={r['build']:r for r in csv.DictReader(f)}
    assert len(inhibit)==37
    with dest.open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('build L_us filter_us bias_request_L bias_request_filter mask7140 mask7160'.split())
        for name,r in inhibit.items():
            l=found.get((name,'7160'))
            b=found[name,'14060']
            assert (l is None)==name.endswith('.pk5')
            for e in (l,b):
                if e:
                    assert [int(e['AN'+str(k)]) for k in range(5)]==[180,8,180,8,100]
            w.writerow([name,l['us'] if l else '',b['us'],1-int(l['RF1']) if l else '',
                        1-int(b['RF1']),r['7140'],r['7160']])


if __name__=='__main__':
    report(Path(sys.argv[1]),Path(sys.argv[2]))

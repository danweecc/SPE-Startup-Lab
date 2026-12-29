"""Offline first-edge validation and matched mixed-load cycle accounting."""
from concurrent.futures import ProcessPoolExecutor
import csv,hashlib,sys
from binascii import crc_hqx
from capture_load import OUT
from autonomous import Pair
from cycle_model import workload,Cycles
from sensor_report import query
from lab import IO

def mixed(i):
    r=workload(i,96)
    probes=[Cycles(c) for c in (r.m,r.p)]
    rows=[]
    before=r.m.irqs[5]
    uart=r.p.irqs[24]+r.p.irqs[32]
    for slot in range(320):
        start=[p.sample()[2] for p in probes]
        r.advance(1)
        rows.append([p.sample()[2]-a for p,a in zip(probes,start)])
    tx=bytes(r.m.tx[1])
    frame=tx[tx.index(b'SP\x01\x01'):]
    end=18+int.from_bytes(frame[4:6],'little')
    assert len(frame)>=end+2 and crc_hqx(frame[:end],65535)==int.from_bytes(frame[end:end+2],'little')
    with (OUT.parent/'budget-study/equivalent.csv').open() as f:
        ref=next(row['ee_sha256'] for row in csv.DictReader(f) if int(row['id'])==i)
    assert hashlib.sha256(r.m.ee).hexdigest()==ref and r.get(132)==1,i
    assert not (r.m.report()['fault'] or r.p.report()['fault']),i
    cat=r.p.irqs[24]+r.p.irqs[32]-uart
    assert cat and r.m.irqs[5]>before
    return [i,r.m.irqs[5]-before,cat,end+2,r.m.eeops['pages'],*[n for col in zip(*rows) for n in (max(col),sum(col)//len(col),sum(x>36000 for x in col))]]

def bursts(i):
    results=[]
    for name in ('silence','carrier','short','intermittent','drop_an4','drop_count','block_ic1'):
        r=Pair(i,graphics=True,journal=True)
        r.frequency_khz=0
        r.advance(480)
        saved=bytes(r.m.ee)
        m=r.m
        base=m.irqs[5]
        nwin=len(r.divider.windows)
        def stimulus(r,us):
            t=us-origin
            active=(name!='silence' and
                    (name!='short' or (t%3700)<200) and
                    (name!='intermittent' or t%12000<3600 or 7500<=t%12000<8600))
            r.frequency_khz=50500 if active and name!='drop_count' else 0
            m.adc[4]=46 if active and name!='drop_an4' else 0
            if name=='block_ic1':
                m.c.put(IO+0x2000,0)
        origin=r.n*500
        r.advance(144,quantum_us=100,stimulus=stimulus)
        r.frequency_khz=m.adc[4]=0
        r.advance(42,quantum_us=100)
        entries=m.irqs[5]-base
        counts=sum(v>0 for _,_,v in r.divider.windows[nwin:])
        q=query(r)
        assert q['fresh'] and not q['state'] and not r.contacts() and m.lines[5]&2 and bytes(m.ee)==saved,(i,name,q,m.report()["fault"],r.get(102),r.divider.windows[-20:])
        assert not m.report()['fault'] and not r.p.report()['fault']
        assert entries<=counts and bool(counts)==(name not in ('silence','drop_count')),(i,name,entries,counts)
        if name=='block_ic1':
            assert not entries and q['flags']&4,(i,name,q,m.report()["fault"],r.get(102),r.divider.windows[-20:])
        else:
            assert not (q['flags']&4),(i,name,q,m.report()["fault"],r.get(102),r.divider.windows[-20:])
            if name in ('carrier','drop_an4'):assert entries==counts,(i,name,entries,counts)
        results.append([i,name,counts,entries,q['flags'],q['counter_only'],q['envelope_only'],q['paired']])
    return results

if __name__=='__main__':
    with ProcessPoolExecutor(6) as pool:
        for fn,header in [(mixed,'id ic1 cat_irq frame_bytes pages peak1 mean1 overruns1 peak2 mean2 overruns2'),(bursts,'id case active_gates ic1 flags counter_only envelope_only paired')]:
            if len(sys.argv)>1 and fn.__name__ not in sys.argv[1:]:continue
            with (OUT/('edge-'+fn.__name__+'.csv')).open('w',newline='') as f:
                w=csv.writer(f,lineterminator='\n')
                w.writerow(header.split())
                for result in pool.map(fn,range(37)):
                    w.writerows(result if fn==bursts else [result])
                    f.flush()

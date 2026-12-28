"""Offline AUTO Full settings+telemetry regression with optional wire pacing."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from binascii import crc_hqx
import csv, hashlib, sys
from cycle_model import workload
from budget_profile import Profile


def trial(task):
    i,ticks=task
    r=workload(i,ticks)
    p=Profile(r.m)
    costs=[]
    committed=0
    for slot in range(320):
        p.total.clear()
        before=p.sample()
        r.advance(1)
        after=p.sample()
        costs.append((after[2]-before[2],slot,p.total.copy()))
        if not committed and r.get(132):committed=slot+1
    peak,slot,_=max(costs)
    tx=bytes(r.m.tx[1])
    start=tx.index(b'SP\x01\x01')
    frame=tx[start:]
    end=18+int.from_bytes(frame[4:6],'little')
    assert len(frame)>=end+2 and crc_hqx(frame[:end],65535)==int.from_bytes(frame[end:end+2],'little')
    with (Path(__file__).resolve().parents[1]/'hardware/budget-study/equivalent.csv').open() as f:
        ref=next(row['ee_sha256'] for row in csv.DictReader(f) if int(row['id'])==i)
    assert hashlib.sha256(r.m.ee).hexdigest()==ref and r.get(132)==1 and committed,i
    assert not (r.m.report()['fault'] or r.p.report()['fault']),i
    return [i,ticks,peak,slot,sum(x[0]>36000 for x in costs),sum(x[0] for x in costs)//320,
            max(x[2]['emit'] for x in costs),max(x[2]['pump_io'] for x in costs),
            committed/2,r.m.storage.waits,r.m.eeops['pages'],end+2,1]


if __name__=='__main__':
    with ProcessPoolExecutor(7) as pool,open(sys.argv[1],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id ticks_per_bit peak slot over mean emit_max pump_max commit_ms busy_returns pages crc_checked_bytes ee_match'.split())
        for result in pool.map(trial,[(i,t) for t in (96,0) for i in range(37)]):
            w.writerow(result)
            f.flush()

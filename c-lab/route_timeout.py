"""Read-only replay of the AUTO route timeout. No synthetic permissions."""
import csv
import sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from itertools import groupby
from panel_endurance import run

ROOT = Path(__file__).resolve().parents[1]/'hardware'/'bounds-study'
FIELDS = 'id build first_trip_ms samples cpu_elapsed source_present reply mask3 peer_ok source_ack source_quiet detector_clear longest_clear_ms longest_peer_clear_ms verify_steps cancellations'.split()


def longest(bits):
    return max((sum(group) for bit,group in groupby(bits) if bit),default=0)/2


def replay(i):
    trace=[]
    times=[]
    cancellations=[]
    previous=0
    def elapsed(r):
        return r.m.c.get(0x100)  # status.ms, first field of the guest report
    def sample(r,phase):
        nonlocal previous
        # panel_endurance finishes by resetting CPU1. Never interpret the
        # reset-to-IDLE transition as firmware cancellation.
        if elapsed(r)<previous:return
        previous=elapsed(r)
        assert phase not in (3,4),(i,phase)
        if phase==0 and len(times)==1 and not r.m.c.get(0x108):
            duration=elapsed(r)-times[0]
            assert 0<=duration<100 and not r.get(60) and not r.contacts() and r.m.lines[5]&2,(i,duration)
            cancellations.append(duration)
            times.clear()
        if phase==5 and len(times)==1:
            times.append(elapsed(r))
        if phase not in (1,2):
            return
        if not times:
            times.append(elapsed(r))
        get=r.get
        assert get(968)
        source=get(129)
        reply=bool(get(1008))
        mask=get(988)==3
        # In AUTO relay_feedback() is boolean. AN2 is also included
        # in the scan latch at 151. This estimates detector quiet only.
        assert get(1015)&0x20000
        trace.append((reply,mask,reply and mask,bool(source&2),
                      bool(source&4),not get(151),phase==2,bool(source&1)))

    result=run(i, sample)
    if result[6]:
        assert result[6:8]==[8,5] and result[12:14]==[1,'timeout'],result
        assert len(times)==2 and 100<=times[1]-times[0]<=101,(i,times)
        duration=times[1]-times[0]
    else:
        assert cancellations and result[13]=='none' and result[5]==128,result
        duration=''
    with (ROOT/'sample.csv').open() as f:
        build=next(row['build'] for row in csv.DictReader(f) if int(row['id'])==i)
    counts=list(map(sum,zip(*trace)))
    return [i,build,result[-1],len(trace),duration,counts[7],*counts[:6],
            longest(t[5] for t in trace),longest(t[2] and t[5] for t in trace),counts[6],len(cancellations)]


if __name__=='__main__':
    with ProcessPoolExecutor(7) as pool,open(sys.argv[1],'w',newline='') as f:
        writer=csv.writer(f,lineterminator='\n')
        writer.writerow(FIELDS)
        for row in pool.map(replay,range(37)):
            writer.writerow(row)
            f.flush()

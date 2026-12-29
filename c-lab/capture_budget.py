"""Cycle-budget sensitivity model, independent of the coalesced guest scheduler."""
import csv
from functools import lru_cache
from pathlib import Path
from ic1_model import EdgeCapture

OUT=Path(__file__).resolve().parents[1]/'hardware'/'bounds-study'
TICK=36000
TOTAL=36*TICK


@lru_cache(None)
def load(khz,gate_ms,cost,clear,reserved,once):
    # Higher IPL work takes the first reserved CPU cycles of each 500 us.
    def available(t):
        whole,part=divmod(t,TICK)
        return whole*(TICK-reserved)+max(0,part-reserved)
    cap=EdgeCapture()
    free=cleared=services=reassert=0
    for start in range(0,TOTAL,gate_ms*81000):
        if once:
            cap.disable()
            cap.clear_flag()
            cap.enabled=True
        for j in range(1,gate_ms*khz//4+1):
            # Two transitions per effective divide-by-eight output period.
            t=start+(j*288000+khz-1)//khz
            when=available(t)
            if when>=cleared:
                cap.clear_flag()
            pending=cap.pending
            cap.edge(t)
            if not pending:
                reassert+=when<free
                begin=max(free,when)
                services+=1
                cleared=begin+clear
                free=begin+cost
                if once:
                    break
    assert free<=available(TOTAL)
    return (services,reassert,round(100*services*cost/TOTAL,5),
            round(100*(available(TOTAL)-services*cost)/TOTAL,5))


if __name__=='__main__':
    with (OUT/'ic1-execution.csv').open() as f, (OUT/'ic1-budget.csv').open('w',newline='') as out:
        w=csv.writer(out,lineterminator='\n')
        w.writerow('build khz gate_ms cost clear priority_cycles strategy entries repending cpu_pct unallocated_pct'.split())
        for r in csv.DictReader(f):
            if r['slice_us']!='100':continue
            freq,gate=int(r['khz']),int(r['gate_ms'])
            for extra,priority in ((0,0),(16,0),(16,3600)):
                cycles=int(r['instructions'])+extra
                clear=int(r['clear_at'])+extra//2
                for once in (False,True):
                    w.writerow([r['build'],freq,gate,cycles,clear,priority,'first' if once else 'every',
                                *load(freq,gate,cycles,clear,priority,once)])

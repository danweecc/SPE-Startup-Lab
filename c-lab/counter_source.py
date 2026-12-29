"""Paired stock runs on virtual hardware only. Hold downstream ADCs fixed."""
from pathlib import Path
import csv,sys
from concurrent.futures import ProcessPoolExecutor
from rf_gate import keyed,jobs,state,Checkpoint


def run(job):
    _,name,*_=job
    rig=keyed(job)
    saved=Checkpoint(rig)
    out=[]
    for pulses,level in [(1,100),(1,0),(0,100),(0,0)]:
        saved.restore()
        with rig.cores(False):
            m=rig.m
            d=rig.board.divider
            assert rig.board.gated and rig.board.counter
            d.windows.clear()
            rig.plant.forward=bool(pulses)
            rig.plant.khz=14060
            m.adc[4]=level
            old=state(rig,name.endswith('.pk1'))[8]
            scans=m.adcounts[4]
            start=rig.elapsed
            first=None
            for _ in range(7000):
                rig.step()
                code=state(rig,name.endswith('.pk1'))[8]
                if code!=old and first is None:
                    first=(rig.elapsed-start)//36
            profile=m.rf_profile
            windows=d.windows[2:]  # discard windows straddling the change
            out.append([name,pulses,level,profile['low'],profile['high'],profile['mult'],
                        m.adcounts[4]-scans,len(windows),sum(n>0 for _,_,n in windows),
                        first,code])
    return out


if __name__=='__main__':
    with ProcessPoolExecutor(7) as pool,open(sys.argv[2],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('build pulses AN4 gate_low gate_high scale scans windows nonzero first_filter_us final_filter'.split())
        for rows in pool.map(run,jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()

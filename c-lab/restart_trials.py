"""Two-processor loss and boundary recall on disposable virtual rigs."""
import csv, sys, tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from restart_store import RestartStore
from auto_radio import run
from edge_recall import setup, Sweep


def trial(task):
    i,case,path=task
    with tempfile.TemporaryDirectory() as d:
        def reopen(): return RestartStore(Path(d)/"state",i,"test-rig")
        if case!='edge':
            return [run(i,side=int(case=='blackout-edit'),scenario=case,store=reopen())]
        z=Sweep(path).impedance(14050)
        r,q=setup(i,z,-50)
        r.key(9)
        for _ in range(6000):
            r.advance(1,stimulus=q)
            if r.get(132): break
        reopen().remember(r)
        image=bytes(r.m.ee)
        rows=[]
        for ppm in (-50,0,50):
            x,b=setup(i,z,ppm,image,reopen())
            recall=int(q.relays.network==b.relays.network)
            x.key(9)
            x.advance(230,stimulus=b)
            assert not x.m.changes and bytes(x.m.ee)==image and not x.m.report()['fault']
            rows.append([i,r.get(65),r.get(101),ppm,x.get(65),x.get(101),recall,b.pulses,len(x.m.changes)])
        return rows


if __name__=='__main__':
    edge=sys.argv[1]=='edge'
    cases=['edge'] if edge else ['blackout','blackout-edit','blackout-both']
    with ProcessPoolExecutor(5) as pool,open(sys.argv[2],"w",newline="") as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(('id saved_khz saved_selector ppm tune_khz tune_selector recalled pulses writes' if edge else
                    'id scenario side target original audit contacts fault1 fault2').split())
        for rows in pool.map(trial,[(i,c,sys.argv[-1]) for i in range(37) for c in cases]):
            w.writerows(rows)
            f.flush()

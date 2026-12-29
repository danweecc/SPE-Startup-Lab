"""Autonomous PA current veto and recovery. Disposable virtual boards."""
from autonomous import Pair, trial
from stock_pickup import csv,OUT,ProcessPoolExecutor

def run(i):
    for side in (1,2):
        trial(i,side)
    r=Pair(i)
    r.advance(320)
    r.key(13)
    r.advance(30)
    p=r.p
    level=r.get(960)
    zero=p.adc[2]
    targets=((300,350,480),(360,441,503),(320,380,480))
    volts=targets[min(2,r.family-1)][level-1]
    p.adc[1]=round(volts/0.782)
    r.advance(200)
    assert r.get(1004)==level
    p.adc[2]=zero+20
    r.advance(20)
    p.port[5]=0
    blocked=r.trace(90)
    assert all(k==0 and b and mask==3 for _,k,b,mask in blocked),(i,blocked)
    p.adc[2]=zero
    recovered=r.trace(150)
    assert recovered[-1][1:]==(3,0,1),(i,recovered)
    p.adc[2]=zero+20
    r.advance(20)
    p.port[5]=4096
    hold=r.trace(90)
    assert all(k==3 for _,k,b,mask in hold) and hold[-1][2:]==(1,3),(i,hold)
    p.adc[2]=zero
    down=r.trace(130)
    assert down[-1][1:]==(0,1,3),(i,down)
    return [i,zero,level,volts,blocked[-1][1],recovered[-1][1],hold[-1][1],down[-1][1]]
if __name__=='__main__':
    with ProcessPoolExecutor(6) as pool,(OUT/'analog-veto.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id zero level target_dV held_tx ready_tx held_rx ready_rx'.split())
        for row in pool.map(run,range(37)):
            w.writerow(row)
            f.flush()

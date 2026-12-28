"""Freeze CPU2 without changing its output latches. Offline stock pair."""
import csv,sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from checkpoint import Checkpoint
from core_matrix import jobs
from rx28 import configured


def trial(job):
    r=configured(job,cat=True,tuner=True)
    m,p=r.m,r.p
    m.adc[5]=p.adc[0]=p.adc[8]=75
    p.adc[1:3]=[500,512 if job[1].endswith(("pk4","pk5")) else 0]
    with r.cores(False):
        r.advance(2800)
        if "CAT NONE" in " ".join(m.screen()):
            r.advance(9000)
    base=Checkpoint(r)
    def pins():
        return (p.lines.get(1,0)>>14&3,m.lines.get(6,0)&3,m.pots[0],
                m.lines.get(5,0)>>1&1,m.lines.get(3,0)>>6&1,
                m.i2c.word(33)>>7&1,m.lines.get(3,0)>>7&1,m.lines.get(0,0)>>7&1)
    rows=[]
    for side in (1,2):
        base.restore()
        with r.cores(False):
            if side==2:r.press(1)
            r.advance(r.time+800)
            r.press(13)
            r.advance(r.time+850)
            r.setptt(side)
            m.adc[:5]=[180,8,180,8,100]
            r.advance(r.time+350)
        tx=Checkpoint(r)
        for mode in ("live","hung","hung_trip","drive_held","swr_held"):
            tx.restore()
            frozen=mode!="live"
            r.held_reset=[False,frozen]
            before=p.now
            start=r.time
            last=pins()
            rows.append([job[1],side,mode,0,*last])
            for j in range(3000):
                if j==200 and mode in ("hung_trip","drive_held","swr_held"):
                    r.board.faults.add("SWR trip" if mode=="swr_held" else "Drive trip")
                if j==1000 and not mode.endswith("_held"):
                    r.setptt(0)
                    m.adc[:5]=[0]*5
                r.step()
                now=pins()
                if now!=last or j in (999,2999):
                    rows.append([job[1],side,mode,r.time-start,*now])
                    last=now
            assert (p.now==before)==frozen
            r.held_reset=[False,False]
    return rows


if __name__=="__main__":
    with ProcessPoolExecutor(7) as pool,open(sys.argv[2],"w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("build side case ms inhibit alc p0 rf1 kin kout rd7 ra7".split())
        for rows in pool.map(trial,jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()

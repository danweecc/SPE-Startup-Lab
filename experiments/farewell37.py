"""Offline power requests synchronized to the original CPU1 farewell tones."""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from checkpoint import Checkpoint
from continuous import PC, BASE
from core_matrix import jobs
from fw import dis
from rx28 import configured


def trial(job):
    r = configured(job,cat=True,tuner=True)
    r.board.schematic = True
    with r.cores(False):
        r.advance(4200)
        r.command(0x90)
        r.advance(4500)
        pre = len(r.m.tx[1])
        r.press(10)
        for _ in range(9000):
            r.step()
            if r.buzzer.pitch and r.time >= 4500:
                break
    snap = Checkpoint(r)
    with r.cores(False):
        r.advance(9500)
    tones = [(a,b-a) for a,b,_,_ in r.buzzer.history if a>=4500 and b-a>=35]
    drop = next((t for t,s in r.board.events if s=='ON_ALIM released'),None)
    if not tones or not drop:
        raise ValueError((job[1],tones,drop,r.m.screen()))
    saved = bytes(r.m.ee)
    code = dis(job[2])
    rows = []
    for case in ('early','late','hold','DTR','remote'):
        snap.restore()
        m = r.m
        at = (tones[0 if case=='early' else -1][0]+10)
        with r.cores(False):
            r.advance(at)
            if case in ('early','late'):
                r.io.kterm()
            elif case=='remote':
                r.io.set(4,True)
            else:
                r.io.set(3 if case=='hold' else 2,True)
            r.advance(drop+150)
            live = int(r.board.live)
            pos = m.u.reg_read(PC)-BASE
            count = len(m.tx[1])
            if live:
                r.command(0x90)
            r.advance(drop+500)
            reply = len(m.tx[1])-count
            if case in ('hold','remote'):
                r.advance(drop+2000)
                r.io.set(3 if case=='hold' else 4,False)
            r.advance(drop+2200)
        def time(label):
            return next((t-4500 for t,s in r.board.events if s==label),None)
        rows.append([job[1],case,pre,''.join('-' if d>100 else '.' for _,d in tones),
                     tones[0][0]-4500,sum(tones[-1])-4500,drop-4500,at-4500,
                     time('ON_ALIM 0'),live,hex(pos),int(code.get(pos)=='b '+hex(pos)),reply,
                     time('ON_ALIM released'),int(r.board.live),int(r.m is m),int(bytes(m.ee)==saved)])
    return rows


if __name__ == '__main__':
    with ProcessPoolExecutor(5) as pool,open(sys.argv[2],'w',newline='') as f:
        w = csv.writer(f,lineterminator='\n')
        w.writerow('build case baseline_bytes tones first_ms end_ms baseline_off_ms wake_ms hold_low_ms live150 pc loop reply_bytes off_ms final_live same_cpu same_ee'.split())
        for rows in pool.map(trial,jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()

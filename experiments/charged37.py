"""Charged PA response to independent application restarts, no physical I/O."""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from core_matrix import jobs
from rx28 import configured
from pa_supply import profiles, Settings, Supply


def trial(args):
    job, event = args
    r = configured(job, cat=True, tuner=True)
    b = r.board
    b.schematic = True
    r.io.set(4, True)
    info = profiles()[r.m.spec['sha']]
    v = (36.,44.1,50.3) if job[1].endswith('pk2') else info['volts']
    b.pa_model = s = Supply(b, Settings(v, info['codes']))
    with r.cores(False):
        r.advance(3300)
        r.press(13)
        r.advance(4200)
        r.setptt(1)
        r.m.adc[:5] = [180,8,180,8,100]
        r.advance(4700)
    def pins():
        m,p = r.m,r.p
        def read(c,port,bit,mask):
            return (c.lines[port] >> bit) & mask if port in c.lines else 'X'
        return (read(m,5,1,1),read(p,5,0,1),read(p,1,14,3),read(p,6,0,3),
                read(m,0,7,1),m.i2c.word(33)>>7 & 1)
    rows = []
    def note(t):
        rows.append([job[1],event,t,*pins(),int(s.enabled),round(s.rail,2),round(s.target,2)])
    note(-0.5)
    if event.startswith('dip'):
        for cpu in (0,1):
            if str(cpu+1) in event:
                r.hold_reset(cpu, True)
        with r.cores(False):
            r.advance(r.time+10)
            r.setptt(0)
            r.m.adc[:5] = [0]*5
            r.advance(r.time+90)
        note(100)
        # Restore the two processor supplies in opposite orders.
        first = 1 if event in ('dip2','dip21') else 0
        r.hold_reset(first, False)
        with r.cores(False):
            r.advance(r.time+150)
        note(250)
        r.hold_reset(1-first, False)
    elif event != 'normal':
        r.reset_cpu(0 if event=='main' else 1)
        if event == 'both':
            r.reset_cpu(0)
    if event == 'isolated':
        r.link = False
    with r.cores(False):
        save = None
        for tick in range(500 if event.startswith("dip") else 0, 5000):
            if tick == 20 and event != 'held':
                r.setptt(0)
                r.m.adc[:5] = [0]*5
            r.step()
            value = (pins(),s.enabled,s.target)
            if value != save or tick in (19,199,999,1499,1999,2999,4999):
                note((tick+1)/2)
                save = value
    return rows


if __name__ == '__main__':
    with ProcessPoolExecutor(5) as pool,open(sys.argv[2],'w',newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow('build event ms RF1 RF0 mask RG01 RA7 KOUT enabled rail target'.split())
        for rows in pool.map(trial,[(j,e) for j in jobs(Path(sys.argv[1]))
                                    for e in (sys.argv[3:] or ('normal','release','held','main','both'))]):
            w.writerows(rows)
            f.flush()

"""Compare stock foreground progress with the same keyed checkpoint and slice."""
import csv,sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from unicorn import UC_HOOK_BLOCK
from rf_gate import keyed,Checkpoint,jobs
from capture_load import OUT

def trial(job):
    r=keyed(job)
    m=r.m
    with (OUT/'ic1.csv').open() as file:
        addr=next(int(row['frequency'],16) for row in csv.DictReader(file) if row['build']==job[1])
    snap=Checkpoint(r)
    blocks=0
    def count(u,pc,size,data):
        nonlocal blocks
        if not m.active:
            blocks+=1
    m.u.hook_add(UC_HOOK_BLOCK,count)
    m.u.ctl_flush_tb()
    rows=[]
    for f,d in [(0,8),(1850,8),(7140,8),(14050,8),(50500,8),(7140,4)]:
        screens=[]
        for key in (False,True):
            snap.restore()
            r.plant.khz=f
            div=r.board.divider
            div.divide=d
            div.windows.clear()
            blocks=0
            r.delta=3600
            start=m.irqs[5],m.writes,len(m.tx[1])
            lcd=bytes(m.lcd[3200:3520])
            reply=change=0
            r.command(128)
            if key:r.press(12)
            divergence=0
            with r.cores(False):
                for n in range(1,1801):
                    r.step()
                    if not reply and len(m.tx[1])>start[2]:reply=n
                    frame=bytes(m.lcd[3200:3520])
                    if not key:screens.append(frame)
                    elif not divergence and screens[n-1]!=frame:divergence=n
                    if not change and bytes(m.lcd[3200:3520])!=lcd:change=n
            mult=m.rf_profile['mult']
            vals=[v*mult for _,_,v in div.windows[1:]]
            rows.append([job[1],f,d,int(key),divergence*100,int.from_bytes(m.u.mem_read(addr,4),"little"),blocks,m.irqs[5]-start[0],m.writes-start[1],reply*100,len(m.tx[1])-start[2],change*100,len(vals),sorted(vals)[len(vals)//2]])
    return rows

if __name__=='__main__':
    with ProcessPoolExecutor(6) as pool,(OUT/'ic1-foreground.csv').open('w',newline='') as out:
        w=csv.writer(out,lineterminator='\n')
        w.writerow('build khz divider display divergence_us ram_khz foreground_blocks services lcd_writes first_tx_us tx_bytes lcd_change_us gates median_khz'.split())
        for rows in pool.map(trial,jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            out.flush()

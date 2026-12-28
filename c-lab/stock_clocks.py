"""Hash-verified original application startup. No physical transport."""
from core_matrix import jobs
from rx28 import configured
from oscillator import PLL
from pathlib import Path
import csv,sys
from concurrent.futures import ProcessPoolExecutor


def trial(job):
    rows=[]
    for sign in (0,1,-1):
        r=configured(job,cat=True,tuner=True)
        r.set_clocks(PLL(ppm=sign*30,start_us=2000,lock_us=1000),
                     PLL(ppm=-sign*30,start_us=2000+sign*1000,lock_us=1000,phase=.5))
        r.advance(1)
        assert r.m.now==r.p.now==0
        r.advance(3000)
        a,b=r.clocks
        assert r.m.now==a.count and r.p.now==b.count
        valid=[row for row in r.trace if all(row[-2:])]
        assert all(c.irqs[0] and d.pb_div==2 for c,d in zip((r.m,r.p),r.clocks)) and valid
        brg=r.p.c.get(0x1f805a30)
        hz=b.pb_hz/(2*(brg+1))
        rows.append([job[0],job[1],sign*30,-sign*30,3,3+sign,a.count,b.count,
                     r.m.irqs[0],r.p.irqs[0],len(valid),valid[0][1],valid[-1][1],
                     int(any('EXPERT' in x for x in r.m.screen())),brg,round(hz,2),round(33e6/hz,5)])
    return rows


if __name__=='__main__':
    with ProcessPoolExecutor(6) as pool, open(sys.argv[2],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id build ppm1 ppm2 ready1_ms ready2_ms count1 count2 irq1 irq2 frames first_ms last_ms splash brg spi_hz estimated_33clocks_us'.split())
        for rows in pool.map(trial,jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()

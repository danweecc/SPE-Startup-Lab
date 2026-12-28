"""Trace rejected range-edge CAT requests without changing the board state by hand."""
from sweep_pair import stock_start, jobs, Path, sys,stock, Sweep,Checkpoint
import csv
from multiband_atu import select_band
from rf_layout import route


def trace(job,band,khz,sweep,writer):
    saved=stock_start(job)
    for preload in [None,5350 if band==10 else 28100]:
        r=saved.restore()
        m=r.m
        cfg=m.rf
        with r.cores(False):
            if preload:
                select_band(r,band,preload)
            try:
                select_band(r,band,khz)
            except RuntimeError:
                pass
            f=m.c.get(cfg['freq'][0])
            actual=m.c.get(cfg['band'])&255
            inp,g,ant=route(m,cfg)
            bypass=m.c.get(cfg['bypass'])&255
        result=['','unverified']+['']*9
        if f==khz and actual==band and (inp,g,ant)==(0,0,1) and not bypass:
            result=stock(Checkpoint(r),band,khz,sweep.impedance(khz))
        writer.writerow([job[0],job[1],khz,preload,f,actual,inp,g,ant,bypass,*result])


if __name__=='__main__':
    j=list(jobs(Path(sys.argv[1])))
    sweep=Sweep(sys.argv[2])
    with open(sys.argv[3],'w',newline='') as out:
        writer=csv.writer(out,lineterminator='\n')
        writer.writerow('profile build khz preload reported band input bank antenna bypass state result ms final transitions bits writes first_ms L C side'.split())
        for i in [4,5,10,26,27]:
            trace(j[i],10,5118,sweep,writer)
            out.flush()

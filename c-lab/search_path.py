"""Measure relay commands and the ideal L-network at every original transition."""
from sweep_pair import jobs, Path, sys, csv, Sweep, stock_start, select_band, run, Live
from plant import network, swr


def trace(job,path,w):
    z=Sweep(path).impedance(3552)
    base=stock_start(job)
    for seed in (None,(45,170,64)):
        r=base.restore()
        if seed:
            r.m.ee[0x10454:0x10457]=bytes(seed)
        last=None
        def record(r,ms,state,current):
            nonlocal last
            if last==(state,current): return
            last=state,current
            l,c,a,b=current
            mode=1 if a else 0
            score=swr(network(3552,z,l,c if a or b else 0,mode))
            w.writerow([job[0],bool(seed),ms,state,l,c,a,b,round(score,5),*r.plant.lc,round(swr(r.plant.z),5)])
        with r.cores(False):
            select_band(r,1,3552)
            run(Live(r),3552,z,60000,power=5,trace=record)


if __name__=='__main__':
    with open(sys.argv[3],'w',newline='') as dst:
        w=csv.writer(dst,lineterminator='\n')
        w.writerow('id seeded ms state L C C_IN C_OUT ideal plant_L plant_C plant_side plant_swr'.split())
        trace(list(jobs(Path(sys.argv[1])))[2],sys.argv[2],w)

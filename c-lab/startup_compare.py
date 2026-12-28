"""Compare AUTO CPU1 startup ELFs at the synthetic reset vector."""
from startup_budget import Reset, Pair, PLL, build, Path, csv, sys


def reset(i,folder):
    build.OUT=Path(folder)
    r=Pair(i,graphics=True,journal=True,events=True,clocks=(PLL(ppm=-30),PLL(ppm=30)))
    r.m.storage.ticks_per_bit=96
    monitor=Reset(r.m)
    while r.m.defer_start and r.n<16:
        r.advance(1)
    assert not r.m.defer_start
    return monitor.finish()


if __name__=='__main__':
    with open(sys.argv[1],'w',newline='') as f:
        out=csv.writer(f,lineterminator='\n')
        out.writerow(('id','before','after'))
        for i in range(37):
            old,new=reset(i,sys.argv[2]),reset(i,sys.argv[3])
            assert new<min(old,28800)
            out.writerow((i,old,new))

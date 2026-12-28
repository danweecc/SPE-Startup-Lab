"""Replay direct and preloaded CI-V requests from identical stock boot images."""
from sweep_pair import stock_start, jobs, Path, sys, csv, ProcessPoolExecutor
from multiband_atu import apply


def probe(job):
    base=stock_start(job)
    rows=[]
    cases=[(0,v) for v in (4999,5000,5002,5116,5117,5118,5119,5120,5121,5374,5499,5500,5501,7166,14334)]+[(5350,5118),(7100,5118)]
    if '--timing' in sys.argv:
        cases=[(-delay,5118) for delay in (1,5,25,50,100,200,450,900)]
        cases += [(0,v) for v in (5099,5100,5101,5149,5150,5151,5175)]
    if '--window' in sys.argv:
        cases=[(0,v) for v in (5099,5100,5118,5122,5124,5125,5126,5129,5130,5131,5135,5139,5140,5141,5149)] if job[1].endswith("pk1") else [(0,5118)]
    if '--ordinal' in sys.argv:
        from tune_tables import tables
        spans=tables()[0][job[0]]
        cases=[(0,lo+6) for lo,hi,*_ in spans if 3500<=lo<3650 or 14000<=lo<14150]
        cases+=[(v,5118) for v in (7005,7035,7055,7085,7105,7130,7155,7180)]
        cases+=[(7105,v) for v in (5005,5030,5055,5080,5118,5130)]
    if '--dense' in sys.argv:
        cases=[(0,v) for v in range(5099,5126)]
    for preload,f in cases:
        r=base.restore()
        m=r.m
        cfg=m.rf
        def request(v):
            apply(r,'load',[[1000,0,0],[60000,0,0]],v,10)
            pkt=bytes.fromhex("fefe00a400")+bytes.fromhex(f"{v*1000:010}")[::-1]+b"\xfd"
            r.send(pkt,1,True)
            r.advance(r.time+450)
            return m.c.get(cfg['freq'][0]),m.c.get(cfg['band'])&255
        with r.cores(False):
            if preload < 0:
                r.advance(r.time-preload)
            elif preload:
                request(preload)
            initial=m.c.get(cfg["freq"][0])
            start=m.c.get(cfg['band'])&255
            freq,band=request(f)
            second=request(f) if band!=10 and 5000<=f<=5500 else ('','')
            last=request(f) if second[0] else ('','')
            rows.append([job[0],preload,start,f,freq,band,*second,*last]+([initial] if "--ordinal" in sys.argv else []))
    return rows


def selected(job):
    if '--dense' in sys.argv:
        return job[0] in (4,5,10,26,27)
    return '--window' in sys.argv or job[1].endswith('pk1') or job[0] in (0,2,6,25)


if __name__=='__main__':
    with ProcessPoolExecutor(4) as pool,open(sys.argv[2],'w',newline='') as dst:
        w=csv.writer(dst,lineterminator='\n')
        w.writerow('profile preload start khz freq1 band1 freq2 band2 freq3 band3'.split()+(['initial'] if '--ordinal' in sys.argv else []))
        for rows in pool.map(probe,[j for j in jobs(Path(sys.argv[1])) if selected(j)]):
            w.writerows(rows)
            dst.flush()

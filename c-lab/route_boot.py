"""Replay virtual EEPROM selector and band combinations, both radio inputs."""
from sweep_pair import jobs, Path, sys, csv, ProcessPoolExecutor, configured, Checkpoint


def route(task):
    job,f,expected,seed,band=task
    r=configured(job,cat=True,tuner=True)
    m=r.m
    for base in (0x8040,0x805b):
        m.ee[base:base+3]=bytes([band,seed,0])
    with r.cores(False):
        r.advance(2800)
        if 'CAT NONE' in str(m.screen()):
            r.advance(r.time+9000)
    base=Checkpoint(r)
    out=[]
    for side in (0,1):
        r=base.restore()
        m=r.m
        with r.cores(False):
            if side:
                r.press(1)
                r.advance(r.time+600)
            b=m.rf['band']+side*m.rf['stride']
            def state():
                return [m.c.get(b)&255,m.c.get(b+2)&65535,m.c.get(b+8)&65535]
            before=state()
            pkt=bytes.fromhex("fefe00a400")+bytes.fromhex(f"{f*1000:010}")[::-1]+b"\xfd"
            r.send(pkt,1-side,True)
            r.advance(r.time+550)
            out.append([job[0],side+1,band,seed,f,expected,m.c.get(m.rf['input'])&1,*before,
                        m.c.get(m.rf['freq'][side]),*state()])
    return out


if __name__=='__main__':
    samples=[(1801,0,2),(3505,1,26),(5118,10,57),(7105,2,79),(10118,3,90),
             (14050,4,94),(18100,5,102),(21200,6,109),(24950,7,116),(28500,8,123)]
    tasks=[(j,f,b,s,v) for j in jobs(Path(sys.argv[1])) if j[0] in (4,5,10,26,27)
           for f,b,s in samples for v in (b,4 if b==2 else 2)]
    with ProcessPoolExecutor(4) as pool,open(sys.argv[2],'w',newline='') as dst:
        w=csv.writer(dst,lineterminator='\n')
        w.writerow('id input stored_band stored_index requested expected active initial_band initial_index initial_slot reported band index slot'.split())
        for rows in pool.map(route,tasks):
            w.writerows(rows)
            dst.flush()

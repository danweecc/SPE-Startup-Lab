"""Full tune runs at one TR0003 load on alternate virtual series."""
from sweep_pair import jobs, Path, sys, csv, ProcessPoolExecutor, Sweep, configured, stock, Checkpoint


def run(args):
    job,identity,path=args
    r=configured(job,cat=True,tuner=True)
    address=0xb3 if job[1].endswith('pk1') else 0x9c
    r.m.ee[address]=identity
    with r.cores(False):
        r.advance(2800)
        if 'CAT NONE' in str(r.m.screen()):
            r.advance(r.time+9000)
    assert r.m.ee[address]==identity
    return [job[0],job[1],hex(address),identity,*stock(Checkpoint(r),1,3552,Sweep(path).impedance(3552))]


if __name__=='__main__':
    ids={0:[13,23,33],2:[42,44,46],5:[21,22,23],6:[61,62],28:[61],34:[61],35:[61,62]}
    tasks=[(j,v,sys.argv[2]) for j in jobs(Path(sys.argv[1])) for v in ids.get(j[0],[])]
    with ProcessPoolExecutor(6) as pool,open(sys.argv[3],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('profile build address identity state result ms final transitions bits writes first_ms L C side'.split())
        for row in pool.map(run,tasks):
            w.writerow(row)
            f.flush()

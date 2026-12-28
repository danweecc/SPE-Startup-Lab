"""Trace live original sample-buffer stores during a virtual PTT exercise."""
from stock_bounds import H,configured,jobs,BASE,Path,csv,sys,ProcessPoolExecutor,UC_HOOK_MEM_WRITE,PC

with (H/'bounds-study/sample.csv').open() as f:
    mapped={r['build']:r for r in csv.DictReader(f)}


def run(job,mode="activity"):
    i,name=job[:2]
    layout=mapped[name]
    if not layout['loop']:return [i,name]+['']*8
    r=configured(job,True,True)
    m=r.m
    r.p.port[6]=r.p.port.get(6,0)|32768
    tags=bytes(1+(n+13)%49 for n in range(72))
    m.ee[0x8200:0x8248]=tags
    r.advance(2200)
    start=int(layout['sample_first'],0)
    size=max(0,-int(layout['gap_bytes']))
    hits=[]
    def access(u,op,a,n,v,_):
        if n==4:hits.append((stage,r.time,hex(u.reg_read(PC)-BASE),a,v))
    m.u.hook_add(UC_HOOK_MEM_WRITE,access,begin=start,end=start+243)
    m.u.ctl_flush_tb()
    stage='idle' if mode=='idle' else 'operate'
    if mode!='idle':r.press(13)
    r.advance(r.time+550)
    if mode=='activity':
        stage='ptt'
        r.setptt(1)
        r.advance(r.time+200)
        stage='signal'
        m.adc[:6]=[160,10,160,10,84,75]
        r.advance(r.time+850)
        stage='release'
        m.adc[:5]=[0]*5
        r.setptt(0)
        r.advance(r.time+550)
    else:r.advance(r.time+1600)
    stage='off'
    r.press(10)
    r.advance(r.time+2200)
    overlap=[h for h in hits if h[3]<start+size]
    ee=int(layout['affected_ee'],0) if size else 0
    return [i,name,len(hits),len(overlap),overlap[0][0] if overlap else '',
            ' '.join(sorted({x[2] for x in hits})),layout['affected_ee'],layout['before'],
            bytes(m.ee[ee:ee+size]).hex(),sum(0x8200<=int(a,16)<0x8248 for _,a,*_ in m.changes)]


if __name__=='__main__':
    from itertools import repeat
    mode=sys.argv[2] if len(sys.argv)>2 else 'activity'
    assert mode in ('activity','idle','operate')
    with ProcessPoolExecutor(6) as pool,open(H/'bounds-study'/(mode+'.csv'),'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id build stores overlap_stores first_phase writers ee before after table_changes'.split())
        for row in pool.map(run,jobs(Path(sys.argv[1])),repeat(mode)):
            w.writerow(row)
            f.flush()

"""Stock guest only, no RAM edits. Clone a keyed checkpoint for each experiment."""
from stock_pickup import keyed, state, jobs, OUT, csv, sys, Path, ProcessPoolExecutor, Checkpoint
from timeline import apply

class Seed:
    def __init__(self,ee=None):self.ee=ee
    def setup(self,job,r):
        if self.ee is not None:r.m.ee[:]=self.ee
        elif job[1].endswith('pk5'):
            r.m.ee[0x104f0:0x104f6]=bytes([4,22,0,12,90,0])

def run(job,extra=False):
    i,name=job[:2]
    r=keyed(job,Seed())
    m=r.m
    with (OUT/'destination.csv').open() as f:
        refs={x['target']:x for x in csv.DictReader(f) if x['case']=='control' and x['build']==name}
    ctl=refs.get('7160',refs['14060'])
    addr=int(ctl['row_addr'],16)
    first=2202 if i==25 else int(ctl['baseline_us'])//100
    def route():
        return '/'.join(map(str,state(r,name.endswith('.pk1'))[5:8]))
    def advance(ms):
        r.advance(r.time+ms)
    def key(k,ms=410):
        r.press(k)
        advance(ms)
    def tx(on):
        r.setptt(int(on))
        r.plant.forward=r.plant.drive=on
        m.adc[:5]=[100,0,100,0,46] if on else [0]*5
        m.adc[8]=100 if on else 0
    def screen():
        return ' '.join(m.screen()).replace('~',' ').split()
    initial=Checkpoint(r)
    data=[]
    for delay in (-100,1600):
        initial.restore()
        r.plant.khz=7160
        with r.cores(False):
            for j in range(9000):
                if j==first+delay:r.plant.khz=7140
                r.step()
            stale=route()
            tx(False)
            advance(420)
            key(13,580)
            rx=route()
        r.delta=18000
        standby=Checkpoint(r)
        with r.cores(False):
            key(17)
            for _ in range(5):
                if 'MANUAL' in ' '.join(screen()[:4]):break
                # SET menu on early models has two entries before MANUAL.
                key(16)
                if _+1==(2 if i in (9,11,24,26,27) else 3):break
            key(17)
        menu=Checkpoint(r)
        for action in (('none','auto','loss') if extra else ('none','plus','undo','auto')):
            auto=action in ('auto','loss')
            (standby if auto else menu).restore()
            m.changes.clear()
            before=bytes(m.ee)
            entered=route()
            result=' '.join(screen()[:5])
            seen=0
            ms=0
            with r.cores(False):
                if auto:
                    apply(r,'load',[[1000,0,0],[60000,0,0]],7140,10)
                    z=50+0j
                    r.plant.loads.profiles[1].values=[(z-50)/(z+50)]*2
                    if m.rf['ptt_first']:
                        r.setptt(1)
                        advance(300)
                        r.press(9)
                    else:
                        key(9,500)
                        r.setptt(1)
                    pre=route()
                    for j in range(32000):
                        if j==700 and action=="loss":r.plant.drive.enabled=False
                        r.step()
                        active=(m.c.get(m.rf['enable'])&255) and (m.c.get(m.rf['state'])&255)<9
                        if active:seen=1
                        if seen and not active or not seen and j>=7000:break
                    ms=(j+1)/2
                    result='exit' if seen and not active else 'timeout' if seen else 'no-start'
                    advance(200)
                    r.setptt(0)
                    advance(420)
                elif 'MANUAL' in result:
                    if action!='none':key(6)
                    if action=='undo':key(5)
                    tx(True)
                    advance(450)
                    pre=route()
                    result=' '.join(screen()[0:4])+' '+m.screen()[4].strip()
                    key(9,1600 if i==24 else 640)
                    tx(False)
                    advance(300)
                else:
                    pre=route()
                    result='menu-failed '+result
            changed=[a for a,(u,v) in enumerate(zip(before,m.ee)) if u!=v]
            log=' '.join(f'{a}:{old}>{new}' for _,a,old,new in m.changes)
            if extra:
                cold=keyed(job,Seed(bytes(m.ee)))
                recall='/'.join(map(str,state(cold,name.endswith('.pk1'))[5:8]))
                result=recall
            data.append([name,delay*100,action,stale,rx,entered,pre,route(),m.c.get(addr)&65535,
                         result,ms,len(m.changes),' '.join(map(hex,changed)),log])
    return data

if __name__=='__main__':
    tasks=list(jobs(Path(sys.argv[1])))
    if len(sys.argv)>2 and sys.argv[2]=='verification':
        affected={x['build'] for x in csv.DictReader((OUT/'filter-sites.csv').open()) if x['ticks']=='500'}
        with ProcessPoolExecutor(6) as pool,(OUT/'stale-verify.csv').open('w',newline='') as f:
            w=csv.writer(f,lineterminator='\n')
            w.writerow('build delta_us case initial rx entered pre final row reboot ms writes changed log'.split())
            f.flush()
            chosen=[t for t in tasks if t[1] in affected]
            for data in pool.map(run,chosen,[True]*len(chosen)):
                w.writerows(data)
                f.flush()
    elif len(sys.argv)>2:
        for row in run(tasks[int(sys.argv[2])]):print(*row)
    else:
        with ProcessPoolExecutor(8) as pool,(OUT/'stale-save.csv').open('w',newline='') as f:
            w=csv.writer(f,lineterminator='\n')
            w.writerow('build delta_us case initial rx entered pre final row result ms writes changed log'.split())
            for data in pool.map(run,tasks):
                w.writerows(data)
                f.flush()

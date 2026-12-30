"""Offline TR0003 comparison. One disposable original or AUTO pair per trial."""
from pathlib import Path
import csv,sys
from concurrent.futures import ProcessPoolExecutor
from core_matrix import jobs
from multiband_atu import BANDS,samples,select_band,Checkpoint,Sweep,run
from rx28 import configured
from plant import swr
from auto_probe import Pair,Probe,catalog


class Live:
    def __init__(self,r):
        self.r=r
    def restore(self):
        return self.r


def stock_start(job):
    r=configured(job,cat=True,tuner=True)
    with r.cores(False):
        r.advance(2800)
        if 'CAT NONE' in str(r.m.screen()):
            r.advance(r.time+9000)
    return Checkpoint(r)


def stock(saved,band,f,z,*,web_bridge=False,response=None,response_seed=1,trace=None,power=5,radio=None):
    r=saved.restore()
    with r.cores(False):
        select_band(r,band,f)
        if web_bridge:
            from relay_bank import Contacts
            from web_rf import FrontEnd
            from power_pickoff import build_for
            r.board.front=FrontEnd(int(build_for(r.m.spec["sha"])[-1]))
            r.plant.calibrated=True
            r.plant.bridge_trim=True
            r.plant.tuner_contacts=Contacts()
            if response:
                r.plant.rf_response(response)
                if radio is not None:
                    r.plant.foldback=radio
                if response_seed != 1:
                    from detector import Detector
                    r.plant.bridge_response=Detector(response_seed)
        v=run(Live(r),f,z,60000,power=power,trace=trace)
    return v['exit_state'],v['outcome'],v['stop_ms'],v['final_SWR'],v['transitions'],v['relay_bits'],v['ee_writes'],v['first_ms'],v['L'],v['C'],v['side']


def points(path):
    return list(samples(Sweep(path)))

def replacement(i,f,z,stuck=(),noisy=False,*,ppm=0,seed=None,replay=False,graphics=False,stock_bridge=None,response_seed=None,source=None):
    r=Pair(i,journal=True,graphics=graphics,raw_bridge=stock_bridge=='cpu1')
    r.frequency_khz=f
    q=Probe(i,z,noisy)
    if source is not None:
        q.source=source
    if stock_bridge:
        from relay_bank import Contacts
        if noisy or replay is not False or stock_bridge not in ("shared","normalized","cpu1"):
            raise ValueError("Stock comparison requires deterministic probes without replay")
        q.relays=Contacts()
        q.stock_bridge=True
        q.normalize_bridge=stock_bridge=="normalized"
    if response_seed is not None:
        if stock_bridge!="cpu1" or seed is not None:
            raise ValueError("Use the raw, calibrated AUTO probe")
        from detector import Detector
        q.bridge_response=Detector(response_seed)
    if ppm:
        step=r.divider.step
        r.divider.step=lambda rig,khz: step(rig,khz*(1+ppm/1000000))
    if seed is not None:
        from detector import Detector
        q.detector=Detector(seed,sigma=float(noisy))
    q.relays.stuck.update(stuck)
    r.advance(240,stimulus=q)
    def bits():
        return (r.m.i2c.word(32)&1023)|((r.m.i2c.word(33)&895)<<10)
    prev=bits()
    transitions=contacts=0
    r.key(9)
    first=None
    result='limit'
    for k in range(41000):
        r.advance(1,stimulus=q)
        now=bits()
        if now!=prev:
            contacts+=(now^prev).bit_count()
            transitions+=1
            prev=now
        if q.on and first is None: first=(k+1)/2
        if r.get(109): continue
        if r.m.report()['fault']:
            result='fault'
        elif r.get(132):
            result='saved'
        elif r.get(72)==4:
            result='no-match'
        elif r.get(72)==3:
            result='matched'
        elif first and r.get(110)==7 and r.get(72)==1 and not q.on:
            result='cancelled'
        elif k>=400 and not first:
            result='no-search'
        else: continue
        break
    assert not q.overlap
    l,c,h=q.relays.network
    final=round(swr(q.model(f,z,l,c if h is not None else 0,h or 0)),4)
    if isinstance(replay,list) and result=='saved':
        saved=bytes(r.m.ee)
        again=Pair(i,journal=True,restart=saved,graphics=graphics)
        again.frequency_khz=f
        plant=Probe(i,z,noisy)
        again.advance(400,stimulus=plant)
        actual=plant.relays.network
        again.key(9)
        again.advance(230,stimulus=plant)
        replay.extend([int(actual==(l,c,h)),again.get(72),again.m.report()['fault'],len(again.m.changes)])
    return r.m.report()['fault'],result,(k+1)/2,final,transitions,contacts,len(r.m.changes),first,l,c,h


def extended(path,i):
    from tune_tables import tables
    s=Sweep(path)
    regular={f for _,f,_ in points(path)}
    spans=tables()[0][i]
    for f,g in zip(s.freq,s.values):
        if f in regular or abs(g)>=1 or not any(a<=f<=b for a,b,*_ in spans):
            continue
        band=10 if 5000<=f<=5500 else 8 if f>=26300 else min(range(len(BANDS)),key=lambda k:min(abs(f-v) for v in BANDS[k][1:]))
        yield band,int(f),s.impedance(f)


def batch(args):
    job,path,out,mode=args
    i,name=job[:2]
    target=Path(out)/f'{mode}-{i:02d}.csv'
    edge=mode.startswith('edge-')
    mode=mode.removeprefix('edge-')
    saved=None
    if mode=='stock':
        saved=stock_start(job)
    done=set()
    if target.exists():
        with target.open() as src:
            done={int(x['khz']) for x in csv.DictReader(src)}
    with target.open('a',newline='') as dst:
        w=csv.writer(dst,lineterminator='\n')
        if dst.tell()==0:
            w.writerow("profile build band khz R X bare state result ms final transitions bits writes first_ms L C side".split())
        for band,f,z in sorted(extended(path,i) if edge else points(path),key=lambda x:abs(x[1]-14050)):
            if f in done: continue
            try:
                a=stock(saved,band,f,z) if mode=='stock' else replacement(i,f,z)
            except Exception as exc:
                print(mode,i,f,repr(exc),flush=True)
                if 'Could not verify ANT1' not in str(exc): raise
                a=['','route-unverified']+['']*9
            w.writerow([i,name,60 if band==10 else BANDS[band][0],f,z.real,z.imag,round(swr(z),4),*a])
            dst.flush()
    return i


if __name__=='__main__':
    fw,path,out,mode,n=sys.argv[1:]
    assert mode in ('stock','auto','edge-stock','edge-auto')
    Path(out).mkdir(parents=True,exist_ok=True)
    profile_jobs=list(jobs(Path(fw))) if mode.endswith('stock') else [(i,x['name']) for i,x in enumerate(catalog())]
    with ProcessPoolExecutor(int(n)) as pool:
        for i in pool.map(batch,[(j,path,out,mode) for j in profile_jobs]):
            print('finished',mode,i,flush=True)

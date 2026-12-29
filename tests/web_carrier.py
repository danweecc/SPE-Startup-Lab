"""Offline sustained carrier, fan and thermal experiments. No ports or devices."""
import csv,sys,re,tempfile,os
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
from web_standby import Lab,ROOT,local_packages

def key(l,k):
    l.r.press(k)
    l.advance(400)

def boot(path):
    l=Lab()
    l.install(path.read_bytes(),path.name)
    l.running=False
    l.advance(10500)
    return l

def signal(l,w=15):
    l.command(dict(op="signal",khz=7140,watts=w,port=1,ant=1,r=50,x=0,enabled=True,ptt=True))

def screen(m):
    return ' '.join(' '.join(m.screen()).replace('~',' ').split())

def sample(l,t):
    r=l.r
    q=r.plant
    return dict(ms=t,level=r.board.power_index,op=int(not(r.m.led&16)),tx=int(not(r.m.led&8)),
                watts=round(q.forward,1),temp=round(q.temp,2),adc=r.m.adc[5],
                a=round(q.fans.rpm[0]),b=round(q.fans.rpm[2]),state=q.state)

def test(path,mode):
    l=boot(path)
    rows=[]
    with tempfile.TemporaryDirectory() as folder:
        os.environ['SPE_STATE_DIR']=folder
        l.command(dict(op='saveState'))
        for level in range(2 if path.suffix=='.pk5' else 3):
            l.command(dict(op='loadState'))
            r=l.r
            for _ in range(3):
                if r.board.power_index==level:break
                key(l,11)
            key(l,13)
            l.advance(1200)
            q=r.plant
            assert r.board.power_index==level,(path.name,level,screen(r.m),r.board.power_index)
            if mode=='heat':
                r.board.gain_db=23
                q.speed=25
            watts=15 if mode=='heat' or path.suffix=='.pk2' else 60
            signal(l,watts)
            last=None
            end=90000 if mode=='normal' and path.name=='08_06_26_A_V3.pk2' else 20000
            for t in range(0,end+1,100):
                if t:l.advance(100)
                v=sample(l,t)
                tag=(v['level'],v['op'],v['tx'],v['state'])
                if tag!=last or t%500==0 or t==100:
                    rows.append(dict(build=path.name,start=level,**v,lcd=screen(r.m)))
                last=tag
                if not r.board.live:break
            l.command(dict(op="release"))
    return rows

def main(fn):
    mode=sys.argv[1]
    dest=ROOT/'evidence'/('carrier-'+mode+'.csv')
    paths=sorted(local_packages(ROOT/'firmware').values(),key=lambda p:(p.name!='08_06_26_A_V3.pk2',p.name))
    if sys.argv[2:]:paths=[p for p in paths if p.name in sys.argv[2:]]
    with ProcessPoolExecutor(int(os.environ.get("SPE_WORKERS",8))) as pool,dest.open('w',newline='',encoding='utf8') as f:
        tasks={pool.submit(fn,p,mode):p for p in paths}
        w=None
        errors=[]
        for task in as_completed(tasks):
            try:rows=task.result()
            except Exception as e:
                errors.append(tasks[task].name)
                print('ERROR',tasks[task].name,repr(e),flush=True)
                continue
            if not w:
                w=csv.DictWriter(f,fieldnames=rows[0])
                w.writeheader()
            w.writerows(rows)
            f.flush()
            print(tasks[task].name,len(rows),flush=True)

        assert not errors,errors

if __name__=='__main__':main(test)

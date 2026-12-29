import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from web_lab import Lab, catalog, base64
from web_bench import CROOT, uploaded
from concurrent.futures import ProcessPoolExecutor

def check(args):
    info,folder=args
    lab=Lab()
    lib=Path(folder)
    p=next(lib.rglob(info['name']))
    raw=p.read_bytes()
    for i in (1,2):lab.slots[i]=uploaded(i,raw,p.name)
    result=lab.command(dict(op='program',cut=2))
    assert not result['flash']['complete'] and not lab.r
    result=lab.command(dict(op='program',cut=0))
    assert result['flash']['complete']
    lab.running=False
    lab.advance(10500)
    s=lab.snapshot()
    assert s['live'] and s['words'] and s['name']==p.name
    lab.command(dict(op="signal",khz=7140,watts=5,gain=12,port=1,ant=1,r=50,x=0,enabled=True,ptt=True))
    lab.advance(250)
    stock=lab.snapshot()
    assert stock["watts"]==5,stock["state"]
    lab.command(dict(op='release'))
    for i,variant in [(1,'1graphic'),(2,'2auto')]:
        path=CROOT/'build'/('cpu'+variant+'.elf')
        lab.slots[i]=uploaded(i,path.read_bytes(),path.name)
    result=lab.command(dict(op='program',cut=0,profile=info['name']))
    assert result['flash']['complete']
    lab.running=False
    for _ in range(26):
        lab.advance(50)
        if lab.r.m.panel_bus.flips and lab.r.g.get(253):break
    s=lab.snapshot()
    assert s['words'] and s['bench']['error']==[0,0] and any(base64.b64decode(s['lcd'])),(p.name,s['bench'])
    lab.command(dict(op='backup'))
    lab.command(dict(op='key',key=17))
    lab.advance(500)
    t=lab.snapshot()
    assert t['lcd']!=s['lcd'] and 'SET' in t['lines'][0],t['lines'][0]
    lab.command(dict(op='restore'))
    return [p.name,stock['watts'],s['words'],t['lines'][0].strip()]
if __name__=='__main__':
    with ProcessPoolExecutor(5) as pool:
        for row in pool.map(check,[(x,sys.argv[1]) for x in catalog()]):print(row,flush=True)

"""Run stock power cycles in the web adapter without a physical serial port."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from web_lab import Lab,catalog

def trial(task):
    profile,folder=task
    name=profile['name']
    lab=Lab()
    lab.handle({},next(Path(folder).rglob(name)).read_bytes(),0,name)
    counts=[]
    for cycle in range(2):
        if cycle:
            lab.command(dict(op='restart'))
        lab.running=False
        lab.advance(3200)
        if 'CAT NONE' in ' '.join(lab.r.m.screen()):lab.advance(6500)
        r=lab.r
        assert r.board.live and not r.board.remote and r.p.port[6]&32768,name
        if not cycle:
            lab.command(dict(op='pins',lines=[True,True,True,True,False,False],ptt=0))
        else:
            assert r.io.level[:6]==[True,True,True,True,False,False],name
        before=lab.snapshot()['audio']['count']
        lab.command(dict(op='key',key=10))
        lab.advance(4800)
        snap=lab.snapshot()
        counts.append((int(snap['live']),snap['audio']['count']-before))
    assert all(not live and tones>0 for live,tones in counts),(name,counts)
    if name=="08_06_26_A_V3.pk2":
        lab.command(dict(op='pins',lines=[True,True,False,False,True,False],ptt=0))
        lab.command(dict(op='restart'))
        lab.running=False
        lab.advance(10000)
        lab.command(dict(op='key',key=10))
        lab.advance(4200)
        assert lab.r.board.live and lab.r.board.remote
        lab.command(dict(op='pins',lines=[True,True,False,False,False,False],ptt=0))
        lab.advance(1000)
        if lab.r.board.live:
            lab.command(dict(op='key',key=10))
            lab.advance(4200)
        assert not lab.r.board.live
    return name,counts
if __name__=='__main__':
    with ProcessPoolExecutor(7) as pool:
        for row in pool.map(trial,[(x,sys.argv[1]) for x in catalog()]):
            print(*row,flush=True)

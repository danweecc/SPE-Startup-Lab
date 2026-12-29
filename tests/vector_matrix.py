"""Check all board profiles using only trusted local AUTO builds."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from web_lab import Lab,catalog

def run(task):
    info,variant=task
    lab=Lab()
    def action(**args):return lab.handle(args,None,0,"")
    action(op="stage",side=1,variant=variant)
    action(op="stage",side=2,variant="2auto")
    action(op="program",profile=info['name'])
    lab.running=False
    lab.advance(650)
    s=lab.snapshot()
    v=s['operating']
    assert v and v['profile']==info['id'] and v['mode']==1 and v['input']==1,(task,v)
    assert v['swrAnt'] is None and v['swrAtu'] is None and v['frequency']==7140000,(task,v)
    assert lab.snapshot()==s
    lab.r.press(17)
    lab.advance(300)
    menu=lab.snapshot()
    assert menu['operating']['mode']==8 and 'SET' in menu['lines'][0],(task,menu['lines'])
    return variant

if __name__=='__main__':
    from collections import Counter
    with ProcessPoolExecutor(7) as pool:
        print(Counter(pool.map(run,[(x,v) for x in catalog() for v in ('1graphic','1auto')])))

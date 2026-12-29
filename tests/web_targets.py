"""Cross-family simulated startup. Supply an external library directory."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from web_lab import Lab,catalog


def trial(task):
    image,target,folder=task
    lab=Lab()
    raw=next(Path(folder).rglob(image)).read_bytes()
    lab.install(raw,image,target)
    lab.running=False
    lab.advance(3200)
    state=lab.snapshot()
    assert state['active']==[image,image] and state['name']==target
    assert state['family']==int(target[-1]) and state['wiring']!='Unknown'
    assert lab.r.board.profile['rails']==target.endswith('.pk1')
    assert lab.r.board.profile['four_m']==target.endswith('.pk2')
    return image,target,state['wiring'],state['live'],' '.join(t.strip() for t in state['lines'] if t.strip())[:88]


if __name__=='__main__':
    names=[x['name'] for x in catalog()]
    chosen=[next(n for n in names if n.endswith('.pk'+str(i)) and n.startswith('08_06_26')) for i in range(1,6)]
    with ProcessPoolExecutor(6) as pool:
        for row in pool.map(trial,[(n,t,sys.argv[1]) for n in chosen for t in chosen]):
            print(*row,flush=True)

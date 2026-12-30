"""Offline settings qualification on private Startup Lab loopback ports."""
import json, os, random, socket, subprocess, tempfile, time, sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen, Request
from urllib.error import HTTPError
from copy import deepcopy
from bridge import Bridge
from rx28 import configured
from core_matrix import jobs
from flash import stock_catalog


def trial(i):
    library, server, output = map(Path, sys.argv[1:4])
    job, = jobs(next(library.rglob(stock_catalog()[i]['name'])))
    output.mkdir(exist_ok=True, parents=True)
    rig = configured(job)
    bridge = Bridge(0)
    labport = bridge.server.getsockname()[1]
    with socket.socket() as sock:
        sock.bind(('127.0.0.1', 0))
        port = sock.getsockname()[1]
    url = f'http://127.0.0.1:{port}/api/settings'
    def send(payload):
        try:
            with urlopen(Request(url, json.dumps(payload).encode(), {'Content-Type':'application/json'}), timeout=600) as f:
                return json.load(f)
        except HTTPError as e:
            return json.load(e)
    with tempfile.TemporaryDirectory() as td, ThreadPoolExecutor(1) as pool, open(output/f'{i}.log','w') as log:
        proc = subprocess.Popen([server.resolve(),'--config',str(Path(td)/'config.json'),'--host','127.0.0.1','--port',str(port),'--serial','LAB'],
                cwd=td,env=dict(os.environ,SPE_LAB_PORT=str(labport)), stdout=log, stderr=subprocess.STDOUT)
        def pump():
            bridge.poll(rig)
            rig.step()
        def call(label,action,**params):
            start=rig.time
            rig.m.changes.clear()
            before=bytes(rig.m.ee)
            future=pool.submit(send,dict(action=action,**params))
            while not future.done():
                pump()
            v=future.result()
            changed=sum(a!=b for a,b in zip(before,rig.m.ee,strict=True))
            summary=dict(ms=rig.time-start,writes=len(rig.m.changes),changed=changed,reply=v)
            (output/f'{i}-{label}.json').write_text(json.dumps(summary,indent=1))
            print(i,label,v.get('result'),v.get('error'),summary['writes'],changed,flush=True)
            assert v.get('ok'),v
            if action in ('readAll','compat'):
                assert not changed and not rig.m.changes
            return v
        try:
            with rig.cores():
                rig.advance(4500)
                deadline=time.monotonic()+30
                while bridge.mode!='clock':
                    bridge.poll(rig)
                    assert proc.poll() is None and time.monotonic()<deadline
                    time.sleep(0.005)
                for _ in range(16000):pump()
                report=call("survey","compat")
                assert report['result']=='safe' and len(report['pages'])==6, report
                assert all(not (p['changed'] or p['missing'] or p['new']) for p in report['pages'])
                b=call('before','readAll',choices=True)
                assert not b.get("locked")
                rng=random.Random(8200+i)
                goal=deepcopy(b)
                for side,pages in goal['scopes'].items():
                    assert pages['POWER-SUPPLY FAN']['FAN MODE']=='Normal'
                    pages['POWER-SUPPLY FAN']['FAN MODE']='Quiet'
                    grid=pages['SET ANTENNA vs. INPUT 1']
                    keys=[k for k in grid if k.startswith("SET 1st")]
                    assert len(keys)==(11 if i==44 else 10)
                    key='SET 1st ANTENNA ON 60m BAND' if i==44 and side=='1' else rng.choice(keys)
                    grid[key]=str(rng.choice([4,5,6]))
                cats=goal['cat']['inputs']
                cats['1'],cats['2']=cats['2'],cats['1']
                for name,target in [('change',goal),('restore',b)]:
                    r=call(name,'restoreAll',backup=target)
                    assert set(r['verified'])=={'1','2'}
                    after=call(name+'-check','readAll')
                    for key in ('cat','scopes','hardware','active','model','firmware'):
                        assert target[key]==after[key],(i,key,after[key])
                return i
        finally:
            bridge.close()
            proc.terminate()
            proc.wait(timeout=10)


if __name__=='__main__':
    if not __debug__ or len(sys.argv) < 4:
        raise SystemExit('Run with assertions enabled: early_dashboard.py LIBRARY SERVER OUTPUT [IDs...]')
    Path(sys.argv[3]).mkdir(parents=True, exist_ok=False)
    with ProcessPoolExecutor(7) as pool:
        print(list(pool.map(trial, map(int,sys.argv[4:]) if sys.argv[4:] else range(38,45))))

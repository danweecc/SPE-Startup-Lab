"""Measure real RF interruptions through the stock web bench on a matched load."""
from web_carrier import boot,signal,key,sample,screen,ROOT,local_packages,csv,os,tempfile

def run():
    path=local_packages(ROOT/'firmware')['08_06_26_A_V3.pk2']
    l=boot(path)
    key(l,11)
    key(l,11)
    key(l,13)
    l.advance(1400)
    l.command(dict(op='saveState'))
    for kind in ('rf','release'):
        for gap in (0,1,20,100,500):
            l.command(dict(op='loadState'))
            r=l.r
            signal(l)
            l.advance(2000)
            assert r.board.power_index==2 and r.plant.forward>1200
            if gap:
                if kind=='release':l.command(dict(op='release'))
                else:r.plant.drive.enabled=False
                l.advance(gap)
                signal(l)
            for delay in range(10,4501,10):
                l.advance(10)
                if r.board.power_index!=2:break
            l.advance(300)
            yield [path.name,kind,gap,delay,2000+gap+delay,r.board.power_index,screen(r.m)]
            l.command(dict(op='release'))
    l.command(dict(op='loadState'))
    r=l.r
    for burst in range(1,13):
        signal(l)
        l.advance(2000)
        yield [path.name,'train',500,2000,2500*burst-500,r.board.power_index,screen(r.m)]
        l.command(dict(op='release'))
        l.advance(500)

if __name__=='__main__':
    with tempfile.TemporaryDirectory() as folder, (ROOT/'evidence/carrier-bursts.csv').open('w',newline='') as f:
        os.environ['SPE_STATE_DIR']=folder
        w=csv.writer(f)
        w.writerow('build gap_type gap_ms after_gap_ms total_ms new_level lcd'.split())
        for row in run():
            print(row[:-1],flush=True)
            w.writerow(row)
            f.flush()

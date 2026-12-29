"""Read the unmodified stock timer inputs after a settled MAX carrier."""
from web_carrier import ROOT,main,boot,key,signal,csv,screen

def test(path,mode):
    def records(filename):
        with (ROOT/"hardware"/"rf-study"/filename).open() as f:
            return [v for v in csv.DictReader(f) if v['build']==path.name]
    limits=records('multiplier-limits.csv')
    l=boot(path)
    r=l.r
    for _ in range(3):
        if r.board.power_index==(1 if path.suffix=='.pk5' else 2):break
        key(l,11)
    key(l,13)
    l.advance(1200)
    signal(l,15 if path.suffix=='.pk2' else 60)
    l.advance(1500)
    def read(addr):
        i=int(addr,16)
        return r.m.c.get(i&~3)>>(8*(i%4))
    v=limits[0]
    code=read(v['selector'])&255 if v['selector'] else ''
    return [dict(build=path.name,code=code,mean_dW=read(v['mean'])&65535,lcd=screen(r.m))]

if __name__=='__main__':main(test)

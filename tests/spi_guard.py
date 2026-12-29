"""Synthetic requests to the replacement receiver only. No stock service calls."""
from spi_compare import Pair,Path,guest,MixedRig,catalog,sys,csv,ProcessPoolExecutor

def exercise(task):
    info,lib=task
    name=info["name"]
    m,_=Pair().install(next(Path(lib).rglob(name)).read_bytes())
    r=MixedRig((info["id"],name,m,guest(2,"2auto").image),2,False)
    p=r.p
    big=name.endswith(".pk1")
    def idle(ms):
        for _ in range(ms*2):r.step()
    idle(1800)
    assert not r.summary()['fault']
    def replace_idle(word):
        for _ in range(40):
            r.step()
            if list(p.spi)==[0]:
                p.spi[0]=word
                r.step()
                return
        raise AssertionError("No idle slot")
    before=r.summary()['audit'][10]
    for level in range(3):
        # Request OPERATE at all three power levels with both CAT inputs selected in turn.
        for side in (0,1):
            mode=(35<<26)|(56<<16)|(level<<4)|64|side
            replace_idle(mode)
            a=r.summary()['audit']
            assert a[8]==mode&0x3ffffff and a[15]==70,(name,a)
            replace_idle(48<<26)
            assert (p.lines.get(1,0)>>14&3)==3
            assert p.lines.get(5,0)&1==int(not big)
    after=r.summary()['audit']
    assert after[10]-before>=6 and after[10]==after[13]
    assert r.summary()['fault']==0
    # The 2K fixture loses AN3. Other models get the local heat stimulus.
    if big:p.adc[3]=0
    else:p.adc[0]=230
    idle(70)
    end=r.summary()
    assert end['fault'] and end['audit'][14]==(4 if big else 2) and end['audit'][15]==100,end
    assert end['mask']==3 and end['rf0']==int(not big)
    return [name,6,after[10]-before,"AN3 loss" if big else "AN0 heat",end['fault'],end['audit'][14],end['audit'][15],end['rf0'],end['mask']]
if __name__=="__main__":
    with ProcessPoolExecutor(4) as pool,open(sys.argv[2],"w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("name requests denied stimulus fault reason fan rf0 mask".split())
        for item in pool.map(exercise,[(x,sys.argv[1]) for x in catalog()]):
            w.writerow(item)
            f.flush()

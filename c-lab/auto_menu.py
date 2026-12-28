"""Verify replacement menus using serial keys, page writes and cold boots."""
from autonomous import Pair
from power_cuts import outside,interrupted


def trial(i):
    r=Pair(i,journal=True,cold=True)
    r.advance(350)
    before=bytes(r.m.ee)
    def press(*keys):
        for key in keys:
            r.key(key)
            r.advance(32)
            assert not r.m.report()['fault'] and not r.contacts(),(i,key,r.m.report())
    press(17,17,16,17)
    assert 'SAVE?' in r.m.screen()[0]
    press(12,12)
    assert bytes(r.m.ee)==before and not r.m.changes
    cuts=[]
    service=r.m.storage.service
    def capture(c):
        if c.storage.pending and not cuts:
            _,a,data=c.storage.pending
            if a==0:
                cuts.append(interrupted(bytes(c.ee),0,data,2))
        service(c)
    r.m.storage.service=capture
    def save(key,n):
        press(key,17,16,17)
        value=r.m.screen()[2].strip()
        press(17)
        for k in range(1200):
            r.advance(1)
            if r.get(132)==n and not r.get(42) and r.get(38) and r.get(110)==1:break
        assert k<1199 and not r.m.report()['fault'] and r.get(58)==1,(i,n,k,r.m.report(),r.get(58))
        r.advance(40)
        return value
    save(17,1)
    expected=bytearray(before)
    expected[1]^=2
    assert outside(r.m.ee)==outside(expected) and len(cuts)==1,i
    original=(r.get(39),r.get(40))
    name=save(14,2)
    assert r.get(39)!=original[0] and r.get(40)==original[1]
    press(1)
    r.advance(320)
    assert r.get(41)==1
    assert save(14,3)==name
    cat=r.get(39)
    assert cat==r.get(40)
    data=bytes(r.m.ee)
    diff=[k for k,(a,b) in enumerate(zip(before,data)) if a!=b and not 0xc000<=k<0xe900]
    assert all(k==1 or 0x8029<=k<0x805f or k in (0x80e4,0x80e5) for k in diff),(i,diff)
    for image,ok in ((cuts[0],False),(data,True)):
        p=Pair(i,journal=True,cold=True,restart=image)
        p.advance(550)
        assert not p.m.report()['fault'] and p.get(38) and p.get(139)==2
        assert outside(p.m.ee)==outside(data if ok else before)
        assert (p.get(39),p.get(40))==((cat,cat) if ok else original)
    return [i,name,len(diff),r.get(132),int(not p.contacts()),p.get(139)]

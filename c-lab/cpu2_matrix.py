"""Replacement CPU2 tests. Inject only virtual pins and ADC samples."""
from autonomous import Pair, IO


def trial(i):
    r=Pair(i,cold=True)
    big=r.family==1
    period=1439 if big else 899 if i in (9,11,20) else 449
    def check(duty,trip=False):
        n=(period*duty+50)//100
        expected=[0 if i==11 else n,0 if big else n]
        measured=[r.p.c.get(IO+k) for k in (0x3020,0x3220)]
        assert measured==expected,(i,duty,measured,expected)
        assert bool(r.p.report()['fault'])==trip,(i,r.p.report())
        assert r.p.lines[1]&49152==49152 and r.m.lines[5]&2
        assert not r.contacts() and not r.m.changes
    r.advance(320)
    check(25)
    css=r.p.c.get(IO+0x9050)
    assert css==(0x13f if big else 0x107) and r.p.c.get(IO+0xa20)==period
    r.p.port[0]|=32768
    if not big: r.p.port[0]|=16384
    r.m.adc[5]=140
    r.advance(80)
    check(70)
    r.m.adc[5]=75
    r.p.adc[0]=105
    r.advance(80)
    check(45)
    r.tach_mask=15^(1<<(i%4))
    r.advance(550)
    check(100,True)
    if big:
        for channel in (3,4,5,8,14):
            r=Pair(i,cold=True)
            r.advance(180)
            check(25)
            if channel==14:
                r.p.port[0]|=16384
            elif channel==8:
                r.p.adc[channel]=1023
            else:
                nominal=r.p.adc[channel]
                r.p.adc[channel]=0
                r.advance(16)
                r.p.adc[channel]=nominal
                r.advance(56)
                check(25)
                r.p.adc[channel]=1023 if i%2 else 0
            r.advance(96)
            check(100,True)
    return [i,r.profile.name,hex(css),period,int(i!=11),int(not big),i%4+1,
            'trip' if big else 'ignored','ignored',3 if big else 0,int(big)]

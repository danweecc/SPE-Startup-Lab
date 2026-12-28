"""Dirty-SRAM startup through the simulator's synthetic reset vector."""
from unittest.mock import patch
from autonomous import Pair, IO
from guest import Guest


def trial(i,fill):
    original=Guest.execute
    entries=[]
    def boot(c,budget):
        c.u.mem_write(0,bytes([fill])*32768)
        result=original(c,budget)
        assert c.reset_entry==0xbfc00000 and c.cp[11,0]==18000
        assert not c.report()['permit'] and not c.report()['fault']
        assert c.c.get(0xa4)==0 and c.c.get(0x90)==0
        assert c.c.get(IO+0xf000)&0x180000==0x80000 and c.clock_writes
        assert c.c.get(IO+0x9000)&0x8000
        entries.append(c.peer)
        return result
    with patch.object(Guest,'execute',boot):
        r=Pair(i,cold=True,journal=True,graphics=True)
    assert sorted(entries)==[0,1]
    assert r.m.lines[5]&2 and r.p.lines[1]&49152==49152
    r.advance(320)
    for c in r.m,r.p:
        assert c.report()['state']==10 and not c.report()['fault'] and c.wdt_feeds
    assert not r.contacts() and not r.m.changes
    assert r.m.c.get(IO+0x7010)&32767==0x2e3
    return [i,hex(fill),hex(r.m.reset_entry),hex(r.p.reset_entry),r.m.wdt_feeds,r.p.wdt_feeds,
            hex(r.m.c.get(IO+0x9050)),hex(r.p.c.get(IO+0x9050))]

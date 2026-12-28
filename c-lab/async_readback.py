"""Read across both banks and the configuration boundary via virtual UART."""
from concurrent.futures import ProcessPoolExecutor
from autonomous import Pair
from serial_config import Link, Local, SPANS
from state_backup import masks, routes
import sys,csv


def trial(i):
    r=Pair(i,journal=True)
    r.m.storage.ticks_per_bit=96
    slots=sorted({x[4] for x in SPANS[i]})
    locations=list(routes(slots))
    # Distinguish adjacent and aliased addresses, including different banks.
    for k,a in enumerate(locations):
        r.m.ee[a:a+3]=bytes([k%128,k%256,(k//256)&3])
    image=bytes(r.m.ee)
    r.advance(340)
    link=Link(Local(r))
    expected=bytes(image[a]&m for a,m in masks(i))+b''.join(image[a:a+3] for a in locations)
    starts=[0,link.fields-5,link.fields+18*len(slots)-7,link.size-60,link.fields-5]
    for offset in starts:
        data=link.rpc(1,offset)
        assert data==expected[offset:offset+60],(i,offset)
    assert link.read()==expected,i
    assert not r.m.report()['fault'] and not r.p.report()['fault'] and image==bytes(r.m.ee)
    return [i,len(starts),len(expected),r.n-340,r.m.storage.waits,1]


if __name__=='__main__':
    with ProcessPoolExecutor(5) as pool,open(sys.argv[1],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id boundary_replies full_bytes slots busy_returns ee_unchanged'.split())
        for row in pool.map(trial,range(37)):
            w.writerow(row)
            f.flush()

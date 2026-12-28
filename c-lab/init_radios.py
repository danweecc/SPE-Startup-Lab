"""Substitute valid configuration words at SPI2, observe CPU2 frequency replies."""
from autonomous import Pair
from settings import choices
from radio_frames import frame
import csv,sys
from concurrent.futures import ProcessPoolExecutor


def run(i):
    r=Pair(i,cold=True)
    r.advance(320)
    out=[]
    for n,row in enumerate(choices(i)):
        tag=int(row['code'])|(int(row['bit7'] or 0)<<7)
        arg=int(row['model_code'] or 255)
        config=3<<16|tag<<8|arg
        values=[None,None]
        seen=set()
        def tick():
            if r.wire.remaining:
                peer,main=r.wire.frame
                kind=main>>26
                if kind in (33,34):
                    seen.add(kind)
                    r.wire.frame=peer,(main&0xff000000)|config
                k=(peer>>26)-5
                if k in (0,1): values[k]=peer&0x1ffff
            r.advance(1)
        for _ in range(18):tick()
        assert seen=={33,34},(i,n,seen)
        targets=[7100,14050] if n%2 else [18100,21200]
        for side,f in enumerate(targets):
            message=frame(row,f)
            if message:r.p.rx[1-side].extend(message)
        for _ in range(32):tick()
        assert not r.p.report()['fault'] and not r.contacts() and not r.m.changes
        for side,f in enumerate(targets):
            result='match' if values[side]==f else 'different'
            out.append([i,n,row['radio'],row['model_code'],row['bit7'],side+1,
                        f if message else '',values[side],result if message else 'nonserial'])
    return out


if __name__=='__main__':
    with ProcessPoolExecutor(5) as pool,open(sys.argv[1],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id row radio model bit7 input requested_khz observed_khz result'.split())
        for rows in pool.map(run,range(37)):
            w.writerows(rows)
            f.flush()

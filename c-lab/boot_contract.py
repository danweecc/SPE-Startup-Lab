"""Observe AUTO reset entry and perturb only simulated peripheral inputs."""
from autonomous import Pair, Core, catalog, IO
from unicorn import UC_MEM_READ
from concurrent.futures import ProcessPoolExecutor
import csv, sys


class Probe(Core):
    def __init__(self,image,side,case):
        self.case=case
        self.order=[]
        super().__init__(image,side,0,strict=side==1)

    def io(self,u,op,a,size,value,data):
        k=a-IO
        if op!=UC_MEM_READ:
            if k in (0x86168,0x86144,0x86068,0x86044,0xf604,0xf008,8):
                self.order.append((k,value))
            if k==0xf008 and self.case=="divider":
                return
            if k==8 and self.case=="watchdog":
                return
        elif k==0xf600 and self.case=="brownout":
            self.c.put(a,2)
        super().io(u,op,a,size,value,data)


def trial(i):
    pair=Pair(i)
    result=[]
    for side,image in enumerate(pair.images):
        for case in ('cold','divider','watchdog','brownout'):
            c=Probe(image,side,case)
            mask=49152 if side else 2
            pin=1 if side else 5
            latch=0x86068 if side else 0x86168
            assert c.order[:2]==[(latch,mask),(latch-36,mask)],c.order
            assert c.lines[pin]&mask==mask
            fault=c.report()['fault']
            assert (fault==0 if case=='cold' else fault&16),(i,side,case,fault)
            assert bool(c.wdt_period)==(case!='watchdog')
            assert c.c.get(IO+0xf600)==0
            result.append([i,catalog()[i]["name"],side+1,case,hex(c.order[0][0]),hex(c.order[1][0]),
                           hex(c.c.get(IO+0xf000)),c.wdt_period//36000,fault])
    return result


if __name__=='__main__':
    with ProcessPoolExecutor(5) as pool,open(sys.argv[1],"w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("profile build cpu case latch_offset direction_offset osccon wdt_ms fault".split())
        for result in pool.map(trial,range(37)):
            w.writerows(result)

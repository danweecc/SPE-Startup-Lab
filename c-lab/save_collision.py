"""Align interrupt flags with the costliest full reply in a paced save."""
import csv,sys,hashlib
from concurrent.futures import ProcessPoolExecutor
from collections import Counter
from async_stress import trial
from build import ELFFile,image_file


class Collision:
    def __init__(self,slot,mode):
        self.slot,self.mode=slot,mode
        self.paths=[]
        self.commits=int(mode=='control' or slot!=508)
        self.expected=0 if mode=='control' else 8
        with image_file('1graphic').open('rb') as f:
            self.sym={s.name:s['st_value'] for s in ELFFile(f).get_section_by_name('.symtab').iter_symbols()}

    def before(self,r,p):
        if r.n+1!=self.slot:return
        c=r.m
        d=c.dispatch
        execute=c.execute
        def observe(n):
            if d.stack:self.paths.append(tuple(d.stack))
            return execute(n)
        c.execute=observe
        if self.mode=='control':return
        def protect():
            c.flag(0x81030,(1<<15)|(1<<19))
        def burst():
            # Leave SPI data and TX timing intact. Align one UART receive,
            # an ADC bank completion and timer request with the reply.
            d.at(self.sym['irq_ack_done'],lambda:c.flag(0x81030,1<<19))
            if self.mode=='nested':
                d.at(self.sym['adc_irq'],lambda:c.flag(0x81030,1))
                d.at(self.sym['on_timer'],lambda:c.rx[1].append(0))
                d.at(self.sym['rx_handler'],protect)
            else:
                c.rx[1].append(0)
                protect()
                c.flag(0x81030,1)
            c.flag(0x81040,2)
        d.at(self.sym['emit' if self.slot in (657,777) else 'foreground'],burst)

    def after(self,r,p,cost):
        if r.n!=self.slot:return
        self.cost=cost
        self.count=Counter(path[-1] for path in self.paths)
        self.depth=max(map(len,self.paths),default=0)
        if self.mode!='control':
            assert all(self.count[v] for v in (0,15,19,27,32)) and self.count[19]>=2,self.paths
            if self.mode=='nested':assert self.depth>=4,self.paths
            assert r.m.lines[5]&2 and not r.contacts()

    def finish(self,r):
        assert not r.m.dispatch.stats['saturated'] and not r.m.scan_log['overrun']
        if not self.commits:
            from autonomous import Pair
            reboot=Pair(r.get(50),graphics=True,journal=True,restart=bytes(r.m.ee))
            reboot.advance(500)
            assert not reboot.m.report()['fault'] and reboot.get(139)==2
            for data in (r.m.ee,reboot.m.ee):
                assert data[:0xc000]==r.base[:0xc000] and data[0xe900:]==r.base[0xe900:]
        self.digest=hashlib.sha256(r.m.ee).hexdigest()


def run(job):
    i,slot,mode=job
    observer=Collision(slot,mode)
    data=trial(i,observer)
    return [i,mode,slot,observer.cost,data[6],data[7],observer.depth,
            *[observer.count[v] for v in (0,15,19,27,31,32)],data[1],observer.commits,observer.digest]


if __name__=='__main__':
    with open(sys.argv[1]) as f:base=list(csv.DictReader(f))
    assert len(base)==37
    jobs=[]
    for r in base:
        i=int(r['id'])
        reply=657 if i==24 else 777
        jobs.append((i,reply,'control'))
        for slot in sorted({reply,int(r['busy_tick'])}):
            jobs.extend((i,slot,m) for m in ('together','nested'))
    with ProcessPoolExecutor(9) as pool,open(sys.argv[2],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id mode target cycles peak peak_tick depth timer int3 int4 adc spi uart replies commits sha256'.split())
        hashes={}
        for row in pool.map(run,jobs):
            w.writerow(row)
            f.flush()
            if row[-2]:assert hashes.setdefault(row[0],row[-1])==row[-1],row
            assert row[4]<28800,row

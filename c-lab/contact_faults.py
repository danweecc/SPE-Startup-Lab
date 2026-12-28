"""Blind relay faults. CPU1 sees only its normal ADC signals."""
import csv,sys
from concurrent.futures import ProcessPoolExecutor
from auto_probe import Pair,Probe,catalog,network,swr


class FaultProbe(Probe):
    def __init__(self,index,case):
        super().__init__(index,82.81447774522718+27.41153343677735j,case=='noise')
        self.seen=set()
        self.case=case
        self.mismatched=0
        self.visited=0
        if case.startswith('stuck'):
            self.relays.stuck.add(case.split('-')[1])
        if case=='short-L3':
            self.relays.actual['L3']=True
            self.relays.stuck.add('L3')

    def __call__(self,r,us):
        if self.case=='intermittent' and not self.on:
            # Fail every second attempt to close L3. Reconnect only with RF off.
            bit=bool(r.m.i2c.word(33)&8)
            if bit and not self.relays.command.get('L3',False):
                self.visited+=1
                if self.visited%2: self.relays.stuck.add('L3')
                else: self.relays.stuck.discard('L3')
            if not bit:
                self.relays.stuck.discard('L3')
        if self.case=='changed-load' and not self.on and r.m.lines.get(0,0)&8192:
            code=self.relays.network
            if code in self.seen:
                self.load=30-25j
            self.seen.add(code)
        before=self.on
        super().__call__(r,us)
        if self.on and not before:
            self.mismatched+=any(self.relays.command.get(k,False)!=self.relays.actual.get(k,False)
                                 for k in self.relays.stuck)


def test(job):
    i,case=job
    q=FaultProbe(i,case)
    r=Pair(i,journal=True)
    r.frequency_khz=14050
    r.advance(320,stimulus=q)
    r.key(9)
    for k in range(15000):
        r.advance(1,stimulus=q)
        if r.get(132) or r.m.report()['fault'] or r.get(72)==3:
            break
    else: raise AssertionError((i,case))
    assert not q.overlap and not r.contacts() and r.m.lines[5]&2
    l,c,h=q.relays.network
    actual=swr(network(14050,q.load,l,c if h is not None else 0,h or 0))
    recall=None
    if r.get(132):
        a=r.get(100)
        x,y,z=r.m.ee[a:a+3]
        recall=round(swr(network(14050,q.load,x,y+256*(z&3),z>>6)),4)
    else:
        assert bytes(r.m.ee)==r.base
    from build import image_file,ELFFile
    with image_file("1auto").open("rb") as file:
        symbols=ELFFile(file).get_section_by_name(".symtab")
        def read(name):
            return r.m.c.get(symbols.get_symbol_by_name(name)[0]["st_value"]&0x1fffffff)
        repeats,delta=read("repeat_count"),read("repeat_delta")
    if delta>500:
        assert not r.get(132)
    return [i,catalog()[i]['name'],case,q.pulses,q.mismatched,r.m.report()['fault'],r.get(132),
            round(actual,4),recall,q.overlap,repeats,delta]


if __name__=='__main__':
    cases=['normal','noise','changed-load','stuck-L3','short-L3','stuck-C5','stuck-C1','stuck-C_IN','intermittent']
    with ProcessPoolExecutor(4) as pool,open(sys.argv[1],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('profile build case pulses wrong_contact_pulses fault commits observed_swr healthy_replay_swr overlap repeats max_delta'.split())
        for row in pool.map(test,[(i,c) for i in (7,8,6,5,25) for c in cases]):
            w.writerow(row)
            f.flush()

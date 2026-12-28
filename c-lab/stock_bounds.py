"""Observe CPU1 EEPROM driver destinations, live table stores and OFF in disposable pairs."""
import csv,sys
from pathlib import Path
from collections import defaultdict,Counter
from concurrent.futures import ProcessPoolExecutor
from unicorn import UC_HOOK_MEM_WRITE
from access37 import drivers,jobs,configured,BASE,A,RA,UC_HOOK_CODE
from storage_audit import SP,PC,V

H=Path(__file__).resolve().parents[1]/'hardware'
with (H/'save-study/bounded.csv').open() as f:
    TABLE={r['build']:r for r in csv.DictReader(f)}


def run(job):
    i,name,b,c=job
    funcs=drivers(b)
    table=TABLE[name]
    results=[]
    for seed in (0,13,27):
        r=configured(job,True,True)
        m=r.m
        r.p.port[6]=r.p.port.get(6,0)|32768
        m.ee[0x8200:0x8248]=bytes(1+(j+seed)%49 for j in range(72))
        initial=bytes(m.ee)
        destinations=defaultdict(set)
        callsites=defaultdict(set)
        stack=set()
        writes=Counter()
        stores=Counter()
        def call(u,pc,size,data):
            a=u.reg_read(A)&0x3ffff
            if funcs[pc-BASE]=='R':
                addr=u.reg_read(V)
                dest=addr&65535
                if (addr&0x1fffffff)>65535:return
                if dest>=min(u.reg_read(SP)&65535,0xe000):
                    stack.add(dest)
                    return
                destinations[dest].add(a)
                callsites[dest].add(hex((u.reg_read(RA)-8)-BASE))
            elif funcs[pc-BASE]=='W':
                writes[phase,a]+=1
        for k in funcs:m.u.hook_add(UC_HOOK_CODE,call,begin=BASE+k,end=BASE+k)
        def record(u,op,a,n,v,data):
            if n>1:stores[phase,hex(u.reg_read(PC)-BASE),hex(a&65535),n]+=1
        if table['ram1']:
            start=int(table['ram1'],16)
            end=int(table['ram2'],16)+int(table['off_bytes'])//2
            m.u.hook_add(UC_HOOK_MEM_WRITE,record,begin=start,end=end-1)
        m.u.ctl_flush_tb()
        phase='boot'
        r.advance(2200)
        boot=bytes(m.ee)
        phase='off'
        r.press(10)
        r.advance(r.time+2200)
        end_image=bytes(m.ee)
        collisions=[(hex(k),' '.join(map(hex,sorted(v))),' '.join(sorted(callsites[k])))
                    for k,v in sorted(destinations.items()) if len(v)>1]
        changes=[]
        for stage,x,y in [('boot',initial,boot),('off',boot,end_image)]:
            for a,(old,new) in enumerate(zip(x,y)):
                if old!=new:changes.append((stage,hex(a),old,new))
        power=[a for where,a,_,_ in changes if where=='off' and 0x8200<=int(a,16)<0x8248]
        results.append(([i,name,seed,len(destinations),len(stack),len(collisions),
                         *[sum(v for (q,a),v in writes.items() if q==p) for p in ('boot','off')],
                         len(changes),len(power),sum(stores.values())],
                        collisions,changes,[(*k,v) for k,v in sorted(stores.items())]))
    return results


if __name__=='__main__':
    from contextlib import ExitStack
    dest=H/'bounds-study'
    dest.mkdir(exist_ok=True)
    with ExitStack() as stack,ProcessPoolExecutor(5) as pool:
        tables=[]
        for filename,fields in [('summary','ram_destinations stack_destinations shared boot_calls off_calls changes off_power wide_stores'),
                                ('shared','ram sources read_callers'),('changes','phase eeprom before after'),
                                ('wide','phase pc ram width count')]:
            f=stack.enter_context((dest/(filename+'.csv')).open('w',newline=''))
            w=csv.writer(f,lineterminator='\n')
            w.writerow(('id build seed '+fields).split())
            tables.append(w)
        for trials in pool.map(run,jobs(Path(sys.argv[1]))):
            for row,*details in trials:
                tables[0].writerow(row)
                for w,detail in zip(tables[1:],details):
                    w.writerows(row[:3]+list(item) for item in detail)

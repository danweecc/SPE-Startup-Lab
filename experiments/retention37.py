"""Virtual application entry. Observe writes to replacement handoff addresses."""
import csv, sys
from pathlib import Path
from core_matrix import jobs
from rx28 import configured
from continuous import IO, PC
from unicorn import UC_HOOK_MEM_WRITE, UC_HOOK_MEM_READ, UC_MEM_READ


def probe(job):
    r=configured(job,cat=True,tuner=True)
    data=[]
    for cpu,chip in enumerate((r.m,r.p),1):
        chip.c.put(IO+0xf600,64)
        chip.u.mem_write(128,bytes([0xa5])*20)
        info=dict(pc=set(),words=set())
        data.append(info)
        def hit(u,op,a,size,v,d):
            if a<148:
                d["pc"].add(hex(u.reg_read(PC)))
                d["words"].add(a)
                d.setdefault("write",r.time)
            elif a==IO+0x7020 and op!=UC_MEM_READ:
                d["addr"]=v&255
            elif a==IO+0x7040:
                d.setdefault("pmp",r.time)
                d.setdefault("first",hex(d.get("addr",0)))
            elif a==IO+0xf600:
                d["rcon"]=True
        chip.u.hook_add(UC_HOOK_MEM_WRITE,hit,info,begin=128,end=147)
        for k in (0xf600,0x7020,0x7040):
            chip.u.hook_add(UC_HOOK_MEM_READ|UC_HOOK_MEM_WRITE,hit,info,begin=IO+k,end=IO+k+3)
    r.advance(5)
    for cpu,d in enumerate(data,1):
        yield [job[1],cpu," ".join(sorted(d["pc"])),len(d["words"]),d.get("write"),
               d.get("rcon",False),d.get("first"),d.get("pmp")]


if __name__=="__main__":
    with open(sys.argv[2],"w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("build cpu writer_pc word_addresses first_write_ms rcon_access first_pmaddr first_bus_ms".split())
        for job in jobs(Path(sys.argv[1])):
            w.writerows(probe(job))

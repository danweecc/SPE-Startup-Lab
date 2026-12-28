"""Read-only stock application audit. Probe virtual MMIO from application entry."""
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import csv, sys
from pathlib import Path
from struct import iter_unpack
from core_matrix import jobs
from continuous import IO
from rx28 import configured
from unicorn import UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_MEM_READ


def scan(buf):
    # Independent basic-block constant reconstruction. Includes physical
    # and cached/uncached aliases. Unresolved pointers remain unknown.
    regs={0:0}
    sites=[]
    delay=False
    for i,(w,) in enumerate(iter_unpack("<I",buf)):
        op,a,b,d=w>>26,(w>>21)&31,(w>>16)&31,(w>>11)&31
        imm=w&65535
        signed=(imm^32768)-32768
        x,y=regs.get(a),regs.get(b)
        if 32<=op<=47 and x is not None:
            addr=(x+signed)&0x1fffffff
            if IO<=addr<IO+16 or IO+0xf600<=addr<IO+0xf610 or 0x1fc02ff8<=addr<0x1fc02ffc:
                sites.append(f"{4*i:x}@{addr:x}")
        if op==15:
            regs[b]=imm<<16
        elif op in (8,9,13) and x is not None:
            regs[b]=(x|imm) if op==13 else (x+signed)&0xffffffff
        elif op==0:
            regs.pop(d,None)
            if x is not None and y is not None and w&63 in (33,37):
                regs[d]=(x+y if w&63==33 else x|y)&0xffffffff
        elif 8<=op<32 or 32<=op<40:
            regs.pop(b,None)
        if delay:
            regs.clear()
        regs[0]=0
        delay=op in (1,2,3,4,5,6,7,20,21,22,23) or (op==0 and w&63 in (8,9))
    return " ".join(sites) or "-"


def probe(job):
    r=configured(job,cat=True,tuner=True)
    stats=[]
    for chip in (r.m,r.p):
        counts=Counter()
        stats.append(counts)
        chip.c.put(IO+0xf600,16)
        chip.c.put(IO,0x8000)
        def tap(u,op,addr,size,value,c):
            k=addr-IO
            if addr<0x100:
                c["ram_read" if op==UC_MEM_READ else "ram_write"]+=1
            elif k<16:
                c["wdt_read" if op==UC_MEM_READ else "wdt_write"]+=1
            elif k==0x5a20:
                if op!=UC_MEM_READ:
                    c["spi"]+=1
                    c.setdefault("first_spi",r.time)
            elif k==0x7020:
                if op!=UC_MEM_READ:
                    c["addr"]=value
            elif k==0x7040:
                held=bool(c["addr"]&4)
                c.setdefault("first_pmp",r.time)
                if held:
                    c.setdefault("hold",r.time)
                elif "hold" in c:
                    c.setdefault("low_again",r.time)
            elif k<0xf610:
                c["rcon"]+=1
            else:
                c["reset"]+=1
        for lo,hi in [(IO,IO+15),(IO+0xf600,IO+0xf61f),(128,147),
                      (IO+0x5a20,IO+0x5a23),(IO+0x7020,IO+0x7023),(IO+0x7040,IO+0x7043)]:
            chip.u.hook_add(UC_HOOK_MEM_READ|UC_HOOK_MEM_WRITE,tap,counts,begin=lo,end=hi)
    r.advance(3500)
    r.press(13)
    r.advance(4000)
    r.setptt(1)
    r.advance(4250)
    r.setptt(0)
    r.advance(4500)
    r.press(10)
    r.advance(8300)
    return [[job[1],n+1,scan(job[n+2]),*[c[key] for key in
            "wdt_read wdt_write rcon reset ram_read ram_write spi".split()],
            *[c.get(k,"") for k in "first_spi first_pmp hold low_again".split()]]
            for n,c in enumerate(stats)]


if __name__=="__main__":
    with open(sys.argv[2],"w",newline="") as f,ProcessPoolExecutor(8) as pool:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("build cpu static_candidates wdt_reads wdt_writes rcon reset ram_reads ram_writes spi_words first_spi_ms first_pmp_ms hold_ms low_again_ms".split())
        for rows in pool.map(probe,jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()

"""Measure interrupt paths in the AUTO guests. Observers never restore state."""
from autonomous import Pair, catalog
from build import ELFFile,image_file
from unicorn import UC_HOOK_CODE
from unicorn.mips_const import UC_MIPS_REG_0,UC_MIPS_REG_HI,UC_MIPS_REG_LO,UC_MIPS_REG_SP
from concurrent.futures import ProcessPoolExecutor
import csv,sys

def trial(i):
    r=Pair(i)
    r.advance(320)
    return [probe(i,cpu) for cpu in (r.m,r.p)]

def probe(i,c):
    role=1+int(c.peer)
    with image_file(f"{role}auto").open("rb") as f:
        sym={s.name:s["st_value"] for s in ELFFile(f).get_section_by_name(".symtab").iter_symbols()}
    u,d=c.u,c.dispatch
    regs=[UC_MIPS_REG_0+j for j in range(1,32)]+[UC_MIPS_REG_HI,UC_MIPS_REG_LO]
    def snapshot():
        return tuple(map(u.reg_read,regs))
    checked=[]
    original=c.execute
    def audit(n):
        if not d.stack:
            return original(n)
        before=snapshot()
        original(n)
        assert before==snapshot(),(i,role,d.stack)
        checked.append(d.stack[-1])
    c.execute=audit
    starts={}
    delays={}
    injected={}
    pending={}
    def inject(name,action):
        injected[name]=clock
        action()
    low=0x7000
    clock=0
    def observe(u,pc,size,data):
        nonlocal low,clock
        low=min(low,u.reg_read(UC_MIPS_REG_SP)&65535)
        if d.stack:
            v=d.stack[-1]
            if pc==0x9d000200+32*v:
                starts[v]=clock
            if pc==sym.get({0:"on_timer",27:"adc_irq",32:"uart_irq",24:"uart_irq",15:"protection_edge",19:"protection_edge"}[v]):
                delays[v]=clock-starts[v]
                if v==32 and "rx" in injected:
                    pending.setdefault("rx",clock-injected["rx"])
                if v in (15,24) and "nested" in injected:
                    pending.setdefault("nested",clock-injected["nested"])
                if v==15 and "again" in injected:
                    pending.setdefault("again",clock-injected["again"])
        clock+=1
    u.hook_add(UC_HOOK_CODE,observe)
    c.step(18000)
    timer=delays[0]
    checked.clear()
    d.at(sym["on_timer"],lambda:inject("rx",lambda:c.rx[1].append(0)))
    if not c.peer:
        d.at(sym["rx_handler"],lambda:inject("nested",lambda:c.flag(0x81030,1<<15)))
        d.at(sym["protection_edge"],lambda:c.flag(0x81030,1<<15))
        d.at(sym["irq_ack_done"],lambda:inject("again",lambda:c.flag(0x81030,1<<15)))
    else:
        d.at(sym["rx_handler"],lambda:inject("nested",lambda:c.rx[0].append(0)))
    c.step(18000)
    assert d.stats["depth"]==(2 if c.peer else 3),(i,checked,list(d.trace)[-6:])
    assert checked.count(0)==1 and checked.count(32)==1
    if c.peer:
        assert checked.count(24)==1 and not c.rx[0]
    else:
        assert checked.count(15)==2,checked
    assert low>=0x6680 and u.reg_read(UC_MIPS_REG_SP)==0xa0007000
    assert pending["rx"]>=delays[32]
    if c.peer:
        assert pending["nested"]>delays[24]
    else:
        assert pending["again"]>pending["nested"]
    return [i,catalog()[i]["name"],role,d.stats["depth"],0x7000-low,low-0x6640,
            timer,delays[27],delays[32],delays.get(15,""),pending["rx"],pending["nested"],pending.get("again","")," ".join(map(str,checked))]

if __name__=="__main__":
    with ProcessPoolExecutor(8) as pool,open(sys.argv[1],"w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("profile build cpu depth stack_bytes margin timer_insns adc_insns uart_insns trip_insns rx_to_handler nested_to_handler reassert_to_handler return_order".split())
        for rows in pool.map(trial,range(37)):
            w.writerows(rows)

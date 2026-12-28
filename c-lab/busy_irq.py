"""Force priority collisions at named foreground boundaries in AUTO."""
from native_irq import (Pair, catalog, image_file, ELFFile, UC_HOOK_CODE,
                        UC_MIPS_REG_SP, UC_MIPS_REG_0, UC_MIPS_REG_HI, UC_MIPS_REG_LO)
from concurrent.futures import ProcessPoolExecutor
import sys, csv


def probe(c, site):
    role = 1 + int(c.peer)
    with image_file("1page" if site=="page_request" else f"{role}auto").open("rb") as f:
        sym = {s.name:s["st_value"] for s in ELFFile(f).get_section_by_name(".symtab").iter_symbols()}
    d, u = c.dispatch, c.u
    count, low = 0, 0x7000
    start, delay, paths = {}, {}, []
    regs = [UC_MIPS_REG_0+j for j in range(1,32)]+[UC_MIPS_REG_HI,UC_MIPS_REG_LO]
    saved = c.execute

    def audit(n):
        if not d.stack:
            return saved(n)
        before = list(map(u.reg_read, regs))
        saved(n)
        assert before == list(map(u.reg_read, regs)), d.stack

    c.execute = audit
    targets = {0:"on_timer", 27:"adc_irq",32:"uart_irq",15:"protection_edge",24:"uart_irq"}

    def observe(u, pc, size, data):
        nonlocal count, low
        low = min(low, u.reg_read(UC_MIPS_REG_SP)&65535)
        if d.stack:
            v = d.stack[-1]
            if v in start and pc == sym[targets[v]]:
                if v==15 and -1 in start:
                    delay.setdefault(-1,count-start[-1])
                delay.setdefault(v,count-start[v])
                paths.append(tuple(d.stack))
        count += 1

    u.hook_add(UC_HOOK_CODE, observe)

    def trigger(v, action):
        def fire():
            start[v] = count
            action()
        return fire

    # Reassert the just-completed ADC bank for deterministic phase alignment.
    def begin():
        d.at(sym["adc_irq"],trigger(0,lambda:c.flag(0x81030,1)))
        d.at(sym["on_timer"],trigger(32,lambda:c.rx[1].append(0)))
        if c.peer:
            d.at(sym["rx_handler"],trigger(24,lambda:c.rx[0].append(0)))
        else:
            d.at(sym["rx_handler"],trigger(15,lambda:c.flag(0x81030,1<<15)))
            d.at(sym["irq_ack_done"],trigger(-1,lambda:c.flag(0x81030,1<<15)))
        c.flag(0x81040,2)

    d.at(sym[site],trigger(27,begin))

    def result():
        assert (27,0,32) in paths and ((27,0,32,15) in paths if role==1 else (27,0,24) in paths), (site,paths,delay)
        assert low>=0x6680 and u.reg_read(UC_MIPS_REG_SP)==0xa0007000
        assert not d.stats["saturated"] and not c.scan_log["overrun"]
        return [role,site,max(map(len,paths)),0x7000-low,low-0x6640,
                delay[0],delay[27],delay[32],delay[15 if role==1 else 24],delay.get(-1,"")]
    return result


def trial(i):
    rows=[]
    for site in ("ee_read","lcd_flush","spi_send","page_request"):
        page=site=="page_request"
        r=Pair(i,page_test=page,seeds=(1,2))
        r.advance(360 if page else 1)
        if page:
            r.key(13)  # cause a real dirty LCD flush during the page request
        frames=r.wire.stats["frames"]
        a,b=probe(r.m,site),probe(r.p,"spi_send")
        reads,writes=r.m.eeops["r"],r.m.writes
        r.advance(1)
        metrics=[r.m.eeops["r"]-reads,r.m.writes-writes,r.wire.stats["frames"]-frames,r.m.eeops["pages"]]
        assert metrics[3 if page else 0] and min(metrics[1:3])>0 and not r.m.changes,(i,site,metrics)
        for result in (a,b):
            rows.append([i,catalog()[i]["name"],site,*result(),*metrics])
    return rows


if __name__=="__main__":
    with ProcessPoolExecutor(6) as pool,open(sys.argv[1],"w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("profile build window cpu site depth stack margin timer adc uart nested repeat reads lcd frames pages".split())
        for rows in pool.map(trial,range(37)):
            w.writerows(rows)

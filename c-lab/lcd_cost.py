"""Count translated instructions in LCD symbols. No inferred CPU cycle timing."""
import csv,sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from unicorn import UC_HOOK_BLOCK,UC_MEM_READ
from autonomous import Pair,IO
from build import image_file,ELFFile

NAMES='lcd_slice lcd_pump panel_lamps schedule tile_pending draw_step'.split()


def run(i):
    r=Pair(i,cold=True,graphics=True,dark=bool(i%2))
    bus=r.m.panel_bus
    counts=Counter()
    def block(u,pc,size,name):
        counts[name]+=size//4
    with image_file('1graphic').open('rb') as f:
        table=ELFFile(f).get_section_by_name('.symtab')
        for name in NAMES:
            s,=table.get_symbol_by_name(name)
            pc=s['st_value']
            r.m.u.hook_add(UC_HOOK_BLOCK,block,name,pc,pc+s['st_size']-1)
    access=bus.access
    def watch(addr,op,value):
        if addr==IO+0x7040:
            if op==UC_MEM_READ: counts['reads']+=1
            elif bus.address&1: counts['cmd']+=1
            else: counts['data']+=1
        access(addr,op,value)
    bus.access=watch
    rows=[]
    for phase in ('boot','change'):
        n=bus.flips
        if n:r.frequency_khz=14050
        for k in range(2000):
            r.advance(1)
            if bus.flips>n and r.get(253): break
        assert bus.flips>n and counts['data'] and counts['lcd_pump'] and not bus.overrun
        rows.append([i,phase,(k+1)/2,*[counts[x] for x in NAMES+['cmd','data','reads']]])
        counts.clear()
    return rows


if __name__=='__main__':
    with ProcessPoolExecutor(4) as pool,open(sys.argv[1],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(['id','phase','ms',*NAMES,'cmd','data','reads'])
        for rows in pool.map(run,range(37)):
            w.writerows(rows)
            f.flush()

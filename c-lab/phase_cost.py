"""MIPS translated block counts. These are not cycle-exact wall times."""
import sys,csv
import build
from autonomous import Pair
from oscillator import PLL
from radio_frames import frame
from concurrent.futures import ProcessPoolExecutor


def trial(task):
    i,stage=task
    if stage:build.OUT=build.ROOT/'build'/'paced'
    r=Pair(i,graphics=True,journal=True,events=True,clocks=(PLL(ppm=-30),PLL(ppm=30)))
    r.advance(350)
    with build.image_file('1graphic').open('rb') as f:
        sym={x.name:x['st_value'] for x in build.ELFFile(f).get_section_by_name('.symtab').iter_symbols()}
    for key in [17,17,16,17]:
        r.key(key)
        r.advance(36)
    r.key(17)
    for line in r.p.serial:line.send(frame(dict(radio='ICOM',model_code=''),14050),9600)
    r.key(160)
    chips=r.m,r.p
    for c in chips:
        c.u.mem_write(0x6640,b'\xa5'*2496)
        c.dispatch.profile()
    peak=[0,0]
    def slot():
        before=[c.dispatch.clock for c in chips]
        r.advance(1)
        for j,c in enumerate(chips):
            peak[j]=max(peak[j],c.dispatch.clock-before[j])
    for _ in range(48):slot()
    assert not any(c.report()['fault'] for c in chips)
    d=r.m.dispatch
    times=[]
    def pulse():
        times.append(d.clock)
        r.m.flag(0x81030,1<<15)
    d.at(sym['spi2_irq'],pulse)
    d.at(sym['protection_edge'],lambda:times.append(d.clock))
    d.at(sym['irq_ack_done'],lambda:times.append(d.clock))
    for _ in range(6):slot()
    assert len(times)==3 and d.stats['depth']>=2,(i,times,d.stats)
    # One edge while idle is logged. Both inputs together must latch.
    assert r.m.irqs[15] and not r.contacts() and r.m.lines[5]&2
    single=r.m.report()['fault']
    r.m.flag(0x81030,0x88000)
    for _ in range(5):slot()
    assert r.m.report()['fault'] and not r.contacts(),(i,times,r.m.irqs,r.m.report())
    return [i,*peak,d.stats['peak_31'],times[1]-times[0],times[2]-times[0],d.stats['depth'],
            *[len(bytes(c.u.mem_read(0x6640,2496)).lstrip(b'\xa5')) for c in chips],
            r.m.eeops['pages'],single,r.m.report()['fault']]


if __name__=='__main__':
    with ProcessPoolExecutor(2) as pool,open(sys.argv[1],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id peak_slot1 peak_slot2 peak_spi_slice entry_instructions ack_instructions depth stack1 stack2 pages single_fault1 fault1'.split())
        for row in pool.map(trial,[(i,'--paced' in sys.argv) for i in range(37)]):
            w.writerow(row)
            f.flush()

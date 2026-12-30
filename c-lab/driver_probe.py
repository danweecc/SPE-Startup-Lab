"""Clocked AUTO protection and conditional K3/K15 reset scenarios."""
import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from active_faults import keyed
from budget_rf import trial


def probe(i):
    r = keyed(i,register_timing=True)
    m,p = r.m,r.p
    bus = m.panel_bus
    def counters():
        return (m.scan_log[0],p.scan_log[0],r.wire.stats['frames'],bus.d.stores)
    before = counters()
    saved = bytes(m.ee)
    m.port[0] &= ~0xc000
    times = [None,None,None]
    for n in range(1,161):
        r.advance(1,recover=True)
        for j,ok in enumerate((r.pad(1,5,1)=='H',all(r.pad(2,1,b)=='H' for b in (14,15)),
                               not r.contacts())):
            if ok and times[j] is None:
                times[j] = n*.5
    return [i,*times,m.adc_ticks,p.adc_ticks,bus.d.rd,bus.d.wr,
            *(a-b for a,b in zip(counters(),before)),m.scan_log['overrun'],p.scan_log['overrun'],
            bus.overrun,bus.d.early,r.wire.ticks,sum(r.wire.stats['overflow'+k] for k in '12'),int(saved==bytes(m.ee))]


def reset(task):
    return trial(task[:3],electrical=True,floating=task[3])+[task[3]]


if __name__=='__main__':
    with ProcessPoolExecutor(6) as pool:
        for name,fn,header,jobs in (
            ('timed',probe,'id bias_off_ms inhibit_both_ms released_ms adc1_ticks adc2_ticks read_ns write_ns an0_cpu1 an0_cpu2 frames stores overrun1 overrun2 pmp_overrun early spi_ticks spi_overflow ee_equal',range(37)),
            ('reset',reset,'id case responsive bias_off_ms first_quiet_ms first_edge_ms edges drive_edge_W pa_edge_W commands ee_equal fault1 fault2 floating',[(i,'reset1',o,f) for i in range(37) for o in (0,1) for f in ('low','high')])):
            with (Path(sys.argv[1])/(name+'.csv')).open('w',newline='') as f:
                w=csv.writer(f,lineterminator='\n')
                w.writerow(header.split())
                for row in pool.map(fn,jobs):
                    w.writerow(row)
                    f.flush()

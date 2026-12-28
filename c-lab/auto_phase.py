"""Repeated CAT, dashboard, LCD, settings and telemetry during a full slot slip."""
import csv,sys
from concurrent.futures import ProcessPoolExecutor,as_completed
from autonomous import Pair
from oscillator import PLL
from radio_frames import frame


def trial(task):
    i,s,staged=task
    if staged:
        import build
        build.OUT=build.ROOT/'build'/'paced'
    r=Pair(i,graphics=True,journal=True,seeds=(91,92),events=True,
           clocks=(PLL(ppm=s),PLL(ppm=-s)))
    r.advance(400)
    chips=r.m,r.p
    for c in chips:c.u.mem_write(0x6640,b'\xa5'*2496)
    start=r.m.now-r.p.now
    fault_at=0
    misses=0
    for j in range(90):
        khz=(7100,14050,18100,21200)[j%4]
        for ch in r.p.serial:ch.send(frame(dict(radio='ICOM',model_code=''),khz),9600)
        r.key(160)
        if 4<=j<9:r.key((17,17,16,17,17)[j-4])
        r.advance(200)
        if (r.get(35),r.get(36))!=(khz,khz): misses+=1
        if any(c.report()['fault'] or c.dispatch.watchdog for c in chips) and not fault_at:
            fault_at=(j+1)*100
    w=r.wire.stats
    return [i,r.profile.name,s,r.m.now-r.p.now-start,fault_at,*[c.report()['fault'] for c in chips],
            *[w[k] for k in ('frames','idle_slave','tx_full1','tx_full2','overflow1','overflow2')],
            r.m.irqs[31],misses,sum(x.overrun for c in chips for x in c.serial),
            len(r.m.tx[1]),r.m.panel_bus.flips,r.m.panel_bus.overrun,r.get(132),
            *[len(bytes(c.u.mem_read(0x6640,2496)).lstrip(b'\xa5')) for c in chips],
            *[c.dispatch.stats['saturated'] for c in chips],*[c.wdt_peak for c in chips]]


if __name__=='__main__':
    with ProcessPoolExecutor(10) as pool,open(sys.argv[1],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow(('id build ppm1 slip_ticks fault_ms fault1 fault2 frames idle full1 full2 overflow1 overflow2 '
                    'spi_isr cat_miss uart_overrun lab_bytes flips lcd_overrun commits stack1 stack2 sat1 sat2 wdt1 wdt2').split())
        failures=[]
        tasks={pool.submit(trial,(i,s,"--paced" in sys.argv)):(i,s) for i in range(37) for s in (-30,30)}
        for t in as_completed(tasks):
            try:
                w.writerow(t.result())
                f.flush()
            except Exception as e:
                print(tasks[t],repr(e),flush=True)
                failures.append(tasks[t])
        if failures:raise RuntimeError(failures)

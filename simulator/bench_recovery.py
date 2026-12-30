"""Offline peripheral and reset trials for stock PIC32 pairs."""
import argparse
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from continuous import IO, PC, BASE
from unicorn import UC_HOOK_MEM_WRITE, UC_MEM_WRITE
from fidelity_run import ROOT, resolve, save
from flash import stock_catalog, load, PF, PAGE
from rx28 import configured
from t6963 import Link
from timed_io import TimedIO, RecoveryBench


def run(task):
    i, name, path, *options = task
    r = configured((i, name, *load(path)), cat=False, tuner=True)
    m, p = r.m, r.p
    m.adc[5] = p.adc[0] = p.adc[8] = 75
    p.c.put(IO + 0x820, 65535)  # initialize PR2 before guest setup
    pr2 = []
    def timer_write(u, op, addr, size, value, data):
        pr2.append((hex(u.reg_read(PC) - BASE), value & 65535))

    p.u.hook_add(UC_HOOK_MEM_WRITE, timer_write, begin=IO + 0x820, end=IO + 0x820)
    d = Link(m, leader_time=True).lcd
    with r.cores(False):
        r.advance(3000)
        if 'CAT NONE' in ' '.join(m.screen()):
            r.advance(9000)
    uart = dict(depth=4, tx_shift=True) if options and options[0] else {}
    a = TimedIO(m, r.time, **uart)
    b = TimedIO(p, r.time, **uart)
    before = len(m.tx[1])
    a.send(b'\x55' * 5 + bytes([1, 128, 128]))
    ic = p.c.get(IO + 0x2800)
    t2 = p.c.get(IO + 0x800)
    div = (1, 2, 4, 8, 16, 32, 64, 256)[(t2 >> 4) & 7]
    period = (p.c.get(IO + 0x820) & 65535) + 1
    pr2_pc = pr2[-1][0] if pr2 else ''
    if ic & 0x8000:
        assert pr2 and pr2[-1][1] == period - 1
    irq = p.irqs[21]
    stamps = set()
    edges = 0
    with r.cores(False):
        for j in range(1200):
            a.advance(r.time)
            b.advance(r.time)
            # 1475 rpm equivalent, two pulses/rev. Preserve timer fractions
            # independently of the scheduler quantum to avoid 450-count aliasing.
            ticks = edges * 36000000 * 60 // (1475 * 4)
            if ticks <= j * 18000:
                stamp = (ticks // div) % period
                b.edge(edges % 2 == 0, stamp)
                stamps.add(stamp)
                edges += 1
            r.step()
    count = p.irqs[21] - irq
    reply = len(m.tx[1]) - before
    # Explicit address probes on a paused bus. No data payload.
    def probe():
        for k, value in ((0x5208, 1), (0x5250, 160), (0x5208, 4)):
            m.io(m.u, UC_MEM_WRITE, IO + k, 4, value, None)
        return m.c.get(IO + 0x5210) & 0x8400

    a.busy_until = a.now + 1
    assert probe() == 0x8000
    a.contended_until = a.now + 1
    assert probe() == 0x8400
    m.io(m.u, UC_MEM_WRITE, IO + 0x5214, 4, 1024, None)
    r.step()
    r.step()
    a.advance(r.time)
    assert probe() == 0
    recovery = RecoveryBench(r)
    addr = PF + 0x80000 - PAGE
    for side in (0, 1):
        recovery.schedule(side, addr, b'test', 0.5)
    r.step()
    recovery.service()
    image = bytes(m.lcd)
    for side in (0, 1):
        recovery.schedule(side, addr, None, 5)
        recovery.arm(side, 1)
        other = (r.p, r.m)[side]
        now = other.now
        # Suppress the selected core for two slices to model lost execution.
        r.held_reset[side] = True
        r.step()
        r.step()
        r.held_reset[side] = False
        recovery.service()
        assert recovery.resets[side] == 1 and other.now > now
        assert recovery.flash[side].pf[-PAGE:][:4] == b'test'
        if not side:
            assert bytes(r.m.lcd) == image and type(r.m.timed_lcd.lcd) is type(d)
        with r.cores(False):
            r.advance(r.time + 3000)
            if 'CAT NONE' in ' '.join(r.m.screen()):
                r.advance(r.time + 6000)
        if not side:
            first = int('Standby' in ' '.join(r.m.screen()))
    lcd = ' '.join(r.m.screen())
    row = [i, name, hex(ic), hex(t2), period, pr2_pc, b.capture.edges, count, b.reads,
           b.capture.dropped, len(stamps) if b.capture.edges else 0, a.nacks, a.collisions, reply, a.lost, a.rejected, *recovery.resets, first,
           int('Standby' in lcd), int('CAT NONE' in lcd)]
    print(row, flush=True)
    return row


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('out', type=Path)
    ap.add_argument('--library', type=Path, action='append', default=[])
    ap.add_argument('--workers', type=int, default=4)
    ap.add_argument('--mx-uart', action='store_true', help='Four FIFO slots plus TX shift register')
    ap.add_argument('--ids', type=int, nargs='+')
    args = ap.parse_args()
    if not __debug__:
        ap.error('Enable assertions')
    os.environ['SPE_FAST'] = 'native'
    os.environ.pop('SPE_LCD_HZ', None)
    jobs = [(r['id'], r['name'], resolve(r, [ROOT/'firmware', *args.library]), args.mx_uart)
            for r in stock_catalog() if not args.ids or r['id'] in args.ids]
    with ProcessPoolExecutor(args.workers) as pool:
        rows = list(pool.map(run, jobs))
    save(args.out, 'id name ic5con t2con period pr2_pc edges irq reads overflow stamps nacks collisions reply_bytes '
         'rx_lost tx_rejected reset1 reset2 first_standby standby cat_none', rows)

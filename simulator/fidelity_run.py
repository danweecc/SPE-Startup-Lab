"""Trace stock guest accesses without modifying the virtual hardware. Offline only."""
import argparse
import csv
import os
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from unicorn import UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE, UC_MEM_READ
from continuous import IO, PC
from flash import digest, load, stock_catalog
from rx28 import configured

ROOT = Path(__file__).resolve().parents[1]


class Recorder:
    """Additional guest-only Unicorn hooks. Host API memory transfers do not count."""
    def __init__(self, chip):
        self.count = Counter()
        self.sites = {}
        self.phase = 'boot'
        self.chip = chip
        self.handle = chip.u.hook_add(UC_HOOK_MEM_READ | UC_HOOK_MEM_WRITE, self.access,
                                      begin=IO, end=IO + 0xfffff)

    def access(self, u, op, addr, size, value, _):
        key = self.phase, addr - IO, size, 'R' if op == UC_MEM_READ else 'W'
        if key not in self.sites:
            self.sites[key] = u.reg_read(PC)
        self.count[key] += 1

    def close(self):
        self.chip.u.hook_del(self.handle)


def resolve(row, roots):
    for root in roots:
        for path in root.rglob(row['name']):
            if digest(path.read_bytes()) == row['sha256']:
                return path
    raise FileNotFoundError(row['name'])


def save(path, header, rows):
    with path.open('w', encoding='utf8', newline='') as f:
        w = csv.writer(f, lineterminator='\n')
        w.writerow(header.split())
        w.writerows(rows)


def run(args):
    row, path, out, supplement = args
    i, name = row['id'], row['name']
    images = load(path)
    if [digest(x) for x in images] != [x['sha'] for x in row['images']]:
        raise ValueError(name)
    r = configured((i, name, *images), cat=True, tuner=True)
    m, p = r.m, r.p
    m.adc[5] = p.adc[0] = p.adc[8] = 75
    hooks = [Recorder(c) for c in (m,p)]
    states = []

    def phase(label, ms, action=None):
        for h in hooks:
            h.phase = label
        before = (sum(m.irqs.values()), sum(p.irqs.values()), r.n, len(m.changes))
        start = r.time
        if action:
            action()
        r.advance(r.time + ms)
        after = (sum(m.irqs.values()), sum(p.irqs.values()), r.n, len(m.changes))
        text = ' '.join(' '.join(m.screen()).replace('~',' ').split())
        states.append([i, name, label, int(r.time-start), *(x-y for x,y in zip(after,before)),
                       m.lines.get(5,0) >> 1 & 1, p.lines.get(5,0) & 1,
                       m.pins(0) >> 14 & 1, len(m.tx[1]), text])

    phase('boot',3000)
    if supplement:
        def channels():
            # Exercise both input FIFOs on each chip without a physical port.
            for peer in (False, True):
                for ch in (0,1):
                    r.send(bytes([0x55]),ch,peer)

        def captures():
            # Explicit interrupt requests reproduce port_sweep's virtual fixture.
            # These are not measured edge timings or claims of timer accuracy.
            for _ in range(15):
                for vector in (5,9,13,17,21):
                    p.flag(0x81030,1 << vector)
                m.flag(0x81030,32)
                p.port[3] ^= 4096
                r.advance(r.time+5)

        phase('uart',180,channels)
        phase('captures',50,captures)
        phase('band',600,lambda:r.press(3))
    else:
        phase('status',250,lambda:r.command(128))
        phase('cat',300,lambda:r.send(bytes.fromhex('fefe00a4000000251400fd'),1,True))
        phase('setup',350,lambda:r.press(17))
        phase('display',max(350,r.key_duration(12)+225),lambda:r.press(12))
        phase('operate',750,lambda:r.press(13))
        m.adc[:5] = [180,8,180,8,100]
        p.adc[1:3] = [480,530 if name.endswith(('pk4','pk5')) else 20]
        phase('ptt',450,lambda:r.setptt(1))
        phase('fault',500,lambda:r.board.faults.add('Drive trip'))
        phase('held',1300)
        r.setptt(0)
        r.board.faults.discard('Drive trip')
        m.adc[:5] = [0]*5
        phase('release',400)
    for h in hooks:
        h.close()
    save(out / f'{i}.csv','id cpu phase offset size op first_pc hits',
         ([i,cpu,k[0],hex(k[1]),*k[2:],hex(h.sites[k]),n]
          for cpu,h in enumerate(hooks,1) for k,n in sorted(h.count.items())))
    save(out / f'{i}-states.csv','id name phase ms irq1 irq2 spi eeprom RF1 RF0 RA14 txbytes lcd',states)
    print(i,name,states[0][-1][:47],flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    parser.add_argument('--library',type=Path,action='append',default=[])
    parser.add_argument('--supplement',action='store_true')
    parser.add_argument('--workers',type=int,default=2)
    parser.add_argument('--ids',type=int,nargs='+')
    a = parser.parse_args()
    if a.supplement:
        a.out = a.out/'supplement'
    os.environ['SPE_FAST'] = 'python'
    rows = {r['id']:r for r in stock_catalog()}
    jobs = [(rows[i],resolve(rows[i],[ROOT/'firmware',*a.library]),a.out,a.supplement)
            for i in sorted(set(a.ids or rows))]
    a.out.mkdir(parents=True,exist_ok=True)
    with ProcessPoolExecutor(a.workers) as pool:
        futures = [pool.submit(run,job) for job in jobs]
        errors = [(job[0]["id"],str(f.exception())) for job,f in zip(jobs,futures) if f.exception()]
        if errors:
            raise RuntimeError(errors)


if __name__ == '__main__':
    main()

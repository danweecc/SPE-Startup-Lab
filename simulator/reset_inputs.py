"""Observe CPU2 inputs while CPU1 is running, held reset and restarting."""
from argparse import ArgumentParser
from collections import Counter, defaultdict
from port_report import scan
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import os
from fidelity_run import ROOT,resolve,save
from flash import load,stock_catalog
from port_sweep import Observer
from rf_gate import keyed
from continuous import IO


class Probe:
    def setup(self,job,r):
        self.obs=Observer(r.p,job[3])


def trial(job):
    row,path=job
    i,name=row['id'],row['name']
    probe=Probe()
    primary,job_code=load(path)
    r=keyed((i,name,primary,job_code),probe)
    p=r.p
    config=[i,name,*(hex(c.c.get(IO+k)) for c in (r.m,p) for k in (0x5a00,0x9060)),
            ' '.join(map(str, sorted(r.m.adcounts))),r.m.adcounts[4],p.adcounts[4]]
    events=[]
    sites=[]
    def mask():
        return p.lines.get(1,0)>>14&3
    def record(stage,adc,irq,masks):
        inputs=probe.obs.flush()
        for key,hits in sorted(inputs.items()):
            sites.append([i,stage,*key,hits])
        events.append([i,name,stage,' '.join(sorted(set(k[0] for k in inputs))),
                       ' '.join(map(str,sorted(adc))),' '.join(map(str,sorted(irq))),
                       ' '.join(map(str,sorted(masks))),*(adc[j] for j in range(9))])
    record('start',p.adcounts.copy(),p.irqs.copy(),{mask()})
    for stage,n in [('keyed',300),('held',1000),('restart',2000)]:
        if stage!='keyed':
            r.hold_reset(0,stage=='held')
        a,b=p.adcounts.copy(),p.irqs.copy()
        masks=set()
        with r.cores(False):
            for _ in range(n):
                r.step()
                masks.add(mask())
        record(stage,p.adcounts-a,p.irqs-b,masks)
    calls=defaultdict(Counter)
    for _,stage,bank,offset,size,pc,ra,hits in sites:
        site=(int(ra,16)&0xffffff)-8 if int(ra,16) else int(pc,16)
        calls[name,'P',site,bank,int(pc,16)][stage]+=hits
    decoded,_,missed=scan([(i,name,None,job_code)],calls,defaultdict(Counter))
    if missed:
        raise RuntimeError((name,'unresolved dynamic sites',missed))
    return events,sites,decoded,config


if __name__=='__main__':
    ap=ArgumentParser(description=__doc__)
    ap.add_argument('out',type=Path)
    ap.add_argument('--library',type=Path,required=True)
    ap.add_argument('--workers',type=int,default=5)
    args=ap.parse_args()
    os.environ['SPE_FAST']='native'
    jobs=[(r,resolve(r,[ROOT/'firmware',args.library])) for r in stock_catalog()]
    with ProcessPoolExecutor(args.workers) as pool:
        events,sites,decoded,configs=zip(*pool.map(trial,jobs))
    args.out.mkdir(parents=True,exist_ok=True)
    save(args.out/'inputs.csv','id name stage ports adc irq masks AN0 AN1 AN2 AN3 AN4 AN5 AN6 AN7 AN8',
         (r for group in events for r in group))
    save(args.out/'sites.csv','id stage port offset size pc ra hits',
         (r for group in sites for r in group))
    save(args.out/'pins.csv','build cpu bank extracted_bits site load access vector_envelope reads phases',
         (r for group in decoded for r in group))
    save(args.out/'config.csv','id name cpu1_spi2con cpu1_pcfg cpu2_spi2con cpu2_pcfg cpu1_adc cpu1_an4 cpu2_an4',configs)

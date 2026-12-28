"""Offline only. No path into AUTO or into a physical transmitter."""
import csv, subprocess, sys, tempfile
from pathlib import Path
from build import ZIG
from detector import Detector, PROFILES
from plant import gamma, network, swr
from sweep_pair import Sweep

F=3552
DRIVER=r"""
#include "match.h"
#include <stdio.h>
int main(void) {
  int v[6]={0,0,0,(31*3552*628+5000)/10000,cap_units(3552,251),0};
  struct estimate z;
  struct match m[4];
  while (scanf("%d%d%d",v,v+1,v+2)==3) {
    int n=fit_integer(v,&z)?analytic(3552,&z,m):0;
    for(int i=0;i<n;i++) printf("%d %d %d ",m[i].l,m[i].c,m[i].side);
    puts("");
  }
}
"""


def trial(load,noise,seed):
    detector=Detector(seed,*PROFILES[noise])
    scores={}
    def score(p):
        if p not in scores:
            g=gamma(network(F,load,*p))
            samples=[detector.sample(5,g,.5) for _ in range(180)][-120:]
            scores[p]=round(10000*sum(r for f,r in samples)/sum(f for f,r in samples))
        return scores[p]
    values=[score(p) for p in [(0,0,0),(31,0,0),(31,251,0)]]
    proposals=yield ' '.join(map(str,values))
    if not proposals: raise ValueError('Estimator rejected input')
    best=min(zip(*[iter(proposals)]*3),key=score)
    initial=swr(network(F,load,*best))
    for step,delta in ((8,16),(4,8),(2,4),(1,2),(1,1),(1,1)):
        l,c,h=best
        candidates=[(a,b,h) for a in (l,l-step,l+step) for b in (c,c-delta,c+delta)
                    if 0<=a<=127 and 0<=b<=1023]
        best=min(candidates,key=score)
    yield [noise,seed,*values,*best,len(scores),round(swr(load),5),round(initial,5),
           round(swr(network(F,load,*best)),5)]


if __name__=='__main__':
    load=Sweep(sys.argv[1]).impedance(F)
    jobs=[trial(load,n,i) for n in PROFILES for i in range(37)]
    with tempfile.TemporaryDirectory() as d:
        source=Path(d)/'probe.c'
        source.write_text(DRIVER)
        exe=Path(d)/'probe.exe'
        subprocess.run([ZIG,'cc','-I.',source,'match.c','-o',exe],check=True)
        lines=subprocess.check_output([exe],text=True,input='\n'.join(next(j) for j in jobs)+'\n').splitlines()
    with open(sys.argv[2],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('noise seed gamma0 gamma1 gamma2 l c side states bare predicted refined'.split())
        for job,line in zip(jobs,lines,strict=True):
            w.writerow(job.send(list(map(int,line.split()))))

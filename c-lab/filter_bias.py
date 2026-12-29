"""Compare an undisturbed virtual key-up with a post-transfer latch upset."""
from autonomous import Pair
from capture_load import OUT
from concurrent.futures import ProcessPoolExecutor
import csv

def run(args):
    i,inject=args
    r=Pair(i,seeds=(i+1,i+100))
    m,p=r.m,r.p
    r.advance(320)
    r.key(13)
    r.advance(30)
    level=r.get(960)
    assert level in (1,2,3)
    target=((300,350,480),(360,441,503),(320,380,480))[min(2,r.family-1)][level-1]
    p.adc[1]=round(target/0.782)
    r.advance(200)
    assert r.get(110)==2
    p.port[5]=0
    when=-1
    bias=release=0
    for j in range(140):
        if r.contacts()==3 and when<0:
            when=j
            if inject:
                chip=m.i2c.chips[33 if r.family==1 else 34]
                chip.reg[21 if r.family==1 else 20]^=4
        r.advance(1)
        bias+=not(m.lines[5]&2)
        release+=(p.lines[1]>>14&3)!=3
    return [i,inject,when,bias,release,m.c.get(0x108),r.contacts()]
if __name__=='__main__':
    with ProcessPoolExecutor(7) as pool,(OUT/'filter-bias.csv').open('w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id inject transfer_step bias_samples release_samples fault contacts'.split())
        for row in pool.map(run,[(i,x) for i in range(37) for x in (0,1)]):
            w.writerow(row)
            f.flush()

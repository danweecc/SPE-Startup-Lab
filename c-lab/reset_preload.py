"""Observe actual latch and direction stores in offline AUTO startup."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from unicorn import UC_HOOK_MEM_WRITE
from continuous import IO,PC
from autonomous import Pair
from oscillator import PLL
from expiry_probe import probe
from fidelity_run import save
from alc_micro import Loop
import sys


def boot(i,variant):
    r=Pair(i,graphics=variant=='graphics',page_test=variant=='page',
           clocks=(PLL(),PLL()),events=True,register_timing=True)
    writes={}
    def trace(u,op,a,size,value,data):
        k=a-IO
        for reg,bits in ((0x86168,2),(0x86144,2),(0x860e4,192),(0x861a8,3),
                         (0x860c4,192),(0x86184,3)):
            if k==reg and value&bits==bits:
                writes.setdefault(k,u.reg_read(PC))
    r.m.u.hook_add(UC_HOOK_MEM_WRITE,trace,begin=IO+0x86000,end=IO+0x861bf)
    r.advance(9)
    expected=[0x86168,0x86144,0x860e4,0x861a8,0x860c4,0x86184]
    assert list(writes)==expected,(i,variant,writes)
    levels=''.join(r.pad(1,p,b) for p,b in [(5,1),(3,6),(3,7),(6,0),(6,1)])
    assert levels=='HLLHH'
    return [i,variant,*(hex(writes[k]) for k in expected),levels]


def trial(i):
    boots=[boot(i,v) for v in ('auto','graphics','page')]
    return boots,probe((i,'reset',i%12))


def alc():
    # Radio ignores the inhibit pin. Sweep ALC independently of that pin.
    for code in (0,64,128,255):
        for requested in (5,10,20):
            for mode in ('connected','opens','absent'):
                m=Loop()
                for _ in range(20000):
                    m.step(requested,code,mode!='absent')
                before=m.drive
                for _ in range(1573):
                    m.step(requested,code,mode=='connected')
                yield [code,requested,mode,round(before,5),round(m.drive,5)]


if __name__=='__main__':
    if not __debug__: raise RuntimeError('Assertions required')
    out=Path(sys.argv[1])
    with ProcessPoolExecutor(6) as pool:
        boots,resets=zip(*pool.map(trial,range(37)))
    save(out/'boot.csv','id variant rf1_set rf1_out rd67_clear rg01_set rd67_out rg01_out levels',
         (r for group in boots for r in group))
    save(out/'recheck.csv','id case offset_ticks mute_ms k3_low_ms k3_high_ms k15_ms fault2 ee_equal immediate_W typical_W slow_W residual_W ignored_W',resets)
    save(out/'alc.csv','P0 requested_W alc before_W edge_W',alc())

"""Original and AUTO startup accesses. Read-only instrumentation of simulated SFRs."""
import csv,sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from unittest.mock import patch
from collections import Counter
from unicorn import UC_HOOK_MEM_READ,UC_HOOK_MEM_WRITE,UC_MEM_READ
import init_matrix as matrix

REGS={0x9800:'CVRCON',0xa000:'CM1CON',0xa010:'CM2CON',0xa060:'CMSTAT'}
matrix.REG.update(REGS)


class Audit(matrix.Trace):
    instances=[]
    def __init__(self,c):
        super().__init__(c)
        self.instances.append(self)
        self.access=Counter()
        for base in REGS:
            c.u.hook_add(UC_HOOK_MEM_READ|UC_HOOK_MEM_WRITE,self.record,
                         begin=matrix.IO+base,end=matrix.IO+base+15)

    def record(self,u,op,a,size,v,data):
        key=(a-matrix.IO)&~15
        self.access['reads' if op==UC_MEM_READ else 'writes']+=1
        if op!=UC_MEM_READ:self.write(u,op,a,size,v,data)


def run(job):
    Audit.instances.clear()
    with patch.object(matrix,'Trace',Audit):
        rows,_,_,_=matrix.run(job)
    assert len(Audit.instances)==4
    results=[]
    for side in (1,2):
        data=[r for r in rows if r[2]==side]
        stock,auto=Audit.instances[side-1::2]
        assert stock.c.peer==auto.c.peer==side-1
        def describe(k):
            return ' '.join(r[3] for r in data if int(r[k],0))
        results.append([*job[:2],side,stock.access['reads'],stock.access['writes'],
                        auto.access['reads'],auto.access['writes'],describe(9),describe(10),describe(11)])
    return results


if __name__=='__main__':
    with ProcessPoolExecutor(4) as pool,open(sys.argv[2],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id build cpu stock_cmp_reads stock_cmp_writes auto_cmp_reads auto_cmp_writes different_common_bits stock_only_bits auto_only_bits'.split())
        for result in pool.map(run,matrix.jobs(Path(sys.argv[1]))):
            w.writerows(result)
            f.flush()

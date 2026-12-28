"""Compare CPU1 virtual U1 and U2 status requests and join PWM/capture evidence."""
import csv,sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from core_matrix import jobs
from rx28 import configured
from continuous import IO,PC
from unicorn import UC_HOOK_MEM_READ,UC_HOOK_MEM_WRITE


def run(job):
    i,name=job[:2]
    r=configured(job,cat=True,tuner=True)
    m=r.m
    reads=[set(),set()]
    pwm=[[],[]]
    def access(u,op,a,size,v,data):
        off=a-IO
        if off in (0x6030,0x6230):
            reads[(off>>9)&1].add(hex(u.reg_read(PC)))
        if off in (0x3220,0x3420):
            pwm[int(off==0x3420)].append((hex(u.reg_read(PC)),v))
    for addr in (0x6030,0x6230,0x3220,0x3420):
        hook=UC_HOOK_MEM_READ if addr>=0x6000 else UC_HOOK_MEM_WRITE
        m.u.hook_add(hook,access,begin=IO+addr,end=IO+addr+3)
    r.advance(3000)
    out=[i,name]
    for ch in (0,1):
        mark=list(map(len,m.tx))
        for byte in [0x55]*5+[1,0x90,0x90]:
            m.rx[ch].append(byte)
            m.flag(0x81040 if ch else 0x81030,512 if ch else 1<<27)
            r.advance(r.time+1)
        r.advance(r.time+150)
        out.extend([len(m.rx[ch]),' '.join(sorted(reads[ch]))])
        for k in (0,1):
            data=bytes(m.tx[k][mark[k]:])
            out.extend((len(data),data[:5].hex()))
    # The 2011 2K may still be starting up at three seconds. Retry
    # unanswered USB requests after the longest fixture delay.
    if not out[12]:
        r.advance(r.time+9000)
        start=len(m.tx[1])
        for byte in [0x55]*5+[1,0x90,0x90]:
            m.rx[1].append(byte)
            m.flag(0x81040,512)
            r.advance(r.time+1)
        r.advance(r.time+150)
        late=bytes(m.tx[1][start:])
        out.extend((len(late),late[:5].hex()))
    else:out.extend(('',''))
    for entries in pwm:
        out.extend((len(entries),' '.join(sorted({f'{pc}={v}' for pc,v in entries}))))
    return out


if __name__=='__main__':
    hardware=Path(__file__).resolve().parents[1]/'hardware'
    with (hardware/'duty.csv').open() as f:duty=list(csv.DictReader(f))
    with (hardware/'init-study/registers.csv').open() as f:
        regs={(r['build'],r['register']):r['stock_value'] for r in csv.DictReader(f) if r['cpu']=='1'}
    with ProcessPoolExecutor(4) as pool,open(sys.argv[2],'w',newline='') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id build u1_left u1_read_pc u1_to_1 prefix11 u1_to_2 prefix12 u2_left u2_read_pc u2_to_1 prefix21 u2_to_2 prefix22 late_usb late_prefix oc2_writes oc2_pc_value oc3_writes oc3_pc_value u1mode u1brg t3con pr3 ic5con ic5_service25 spi04_25 spi04_75'.split())
        for row in pool.map(run,jobs(Path(sys.argv[1]))):
            name=row[1]
            d={r['duty']:r for r in duty if r['build']==name}
            w.writerow(row+[regs[name,k] for k in ('U1MODE','U1BRG','T3CON','PR3')]+
                       [d['25']['IC5CON'],d['25']['serviced'],d['25']['values'],d['75']['values']])
            f.flush()

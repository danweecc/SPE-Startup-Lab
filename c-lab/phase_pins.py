"""Compare observed SFR writes, without assuming undocumented output defaults."""
from init_matrix import Trace,REG,configured,Pair,jobs,Path,ProcessPoolExecutor,csv,sys
from oscillator import PLL
import re

for j in range(7):
    REG[0x86020+64*j]='LAT'+'ABCDEFG'[j]


class PadTrace(Trace):
    def write(self,u,op,a,size,v,data):
        if 0x86000<=a&0xfffff<0x861c0 and a%64//16==1:
            a+=16  # PORT writes update the output latch
        super().write(u,op,a,size,v,data)

    def bits(self,pad):
        index=ord(pad[1])-65
        mask=1<<int(pad[2:])
        def read(base):
            known,value=self.reg.get(base,(0,0))
            return str(int(bool(value&mask))) if known&mask else '?'
        return ''.join(read(0x86000+64*index+x) for x in (0,32,48))+(read(0x9060) if index==1 else '-')


def owners(t,pad):
    # Module enabled at the endpoint is evidence of a possible mux owner.
    # It does not establish actual electrical drive or package bonding.
    roles=[]
    def enabled(k):
        mask,value=t.reg.get(k,(0,0))
        return bool(mask&value&0x8000)
    for role,k,pads in (
        ('U1',0x6000,'RF2 RF3'),('U2',0x6200,'RF4 RF5'),
        ('SPI1',0x5800,'RF6 RF7 RF8'),('SPI2',0x5a00,'RG6 RG7 RG8'),
        ('I2C1',0x5000,'RG2 RG3'),('I2C2',0x5200,'RA2 RA3'),
        ('PMP',0x7000,'RE0 RE1 RE2 RE3 RE4 RE5 RE6 RE7 RB15 RD4 RD5')):
        if pad in pads.split() and enabled(k):roles.append(role)
    for j in range(4):
        if pad=='RD'+str(j) and enabled(0x3000+j*512):roles.append('OC'+str(j+1))
        if pad=='RD'+str(j+8) and enabled(0x2000+j*512):roles.append('IC'+str(j+1))
    if pad=='RC3' and enabled(0xc00) and t.reg[0xc00][1]&2:roles.append('T4CK')
    if pad.startswith('RB') and t.bits(pad)[3]=='0' and enabled(0x9000):
        roles.append('AN'+pad[2:])
    if pad in ('RC12','RC15'):roles.append('OSC-model')
    return '+'.join(roles) or '-'


def trial(task):
    job,stage=task
    if stage:
        import build
        build.OUT=build.ROOT/'build'/'paced'

    i,name=job[:2]
    stock=configured(job,cat=True,tuner=True)
    auto=Pair(i,clocks=(PLL(),PLL()),graphics=True,journal=True,events=True)
    traces=[[PadTrace(c) for c in (r.m,r.p)] for r in (stock,auto)]
    stock.advance(3000)
    auto.advance(600)
    rows=[]
    with open('../hardware/pin-builds.csv',encoding='utf-8-sig') as f:
        for p in csv.DictReader(f):
            pad=p['Pad']
            cpu=int(p['CPU'][-1])
            a,b='----','----'
            status='fixed'
            if re.fullmatch('R[A-G][0-9]+',pad):
                a,b=[t[cpu-1].bits(pad) for t in traces]
                status=' '.join(key for key,x,y in zip(('direction','latch','odc','digital'),a,b)
                                if x!=y and '?' not in (x,y))
                if not status:status='unresolved' if '?' in a+b else 'equal'
            modules=[owners(t[cpu-1],pad) for t in traces] if status!='fixed' else ['-','-']
            rows.append([i,name,cpu,p['Pin'],pad,p['2011 2K net'],p[name],a,b,status,*modules])
    assert len(rows)==200
    return rows


if __name__=='__main__':
    with ProcessPoolExecutor(2) as pool,open(sys.argv[2],'w',newline='',encoding='utf8') as f:
        w=csv.writer(f,lineterminator='\n')
        w.writerow('id build cpu pin pad reference_net stock_role stock_TLOD auto_TLOD comparison stock_module auto_module'.split())
        for rows in pool.map(trial,[(j,'--paced' in sys.argv) for j in jobs(Path(sys.argv[1]))]):
            w.writerows(rows)
            f.flush()

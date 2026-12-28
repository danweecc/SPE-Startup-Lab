"""Compare actual guest SFR write masks during cold start. Never read a device."""
import csv,sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch
from unicorn import UC_HOOK_MEM_WRITE
from continuous import IO,PC
from core_matrix import jobs
from rx28 import configured
from guest import Guest
from autonomous import Pair

REG={0:'WDTCON',0xf000:'OSCCON',0xf200:'DDPCON',0xf230:'SYSKEY',
     0xf600:'RCON',0x81000:'INTCON',0x82000:'BMXCON',0x83000:'DMACON',0x84000:'CHECON'}
def bank(base,names):
    for n,name in enumerate(names.split()):
        if name!='-': REG[base+16*n]=name
for j in range(5):
    bank(0x600+j*512,f'T{j+1}CON TMR{j+1} PR{j+1}')
    bank(0x2000+j*512,f'IC{j+1}CON')
    bank(0x3000+j*512,f'OC{j+1}CON OC{j+1}R OC{j+1}RS')
for j in range(2):
    bank(0x5000+j*512,' '.join('I2C'+str(j+1)+s for s in 'CON STAT ADD MSK BRG'.split()))
    bank(0x5800+j*512,f'SPI{j+1}CON SPI{j+1}STAT - SPI{j+1}BRG')
    bank(0x6000+j*512,f'U{j+1}MODE U{j+1}STA - - U{j+1}BRG')
bank(0x7000,'PMCON PMMODE - - - PMAEN')
bank(0x9000,'AD1CON1 AD1CON2 AD1CON3 - AD1CHS AD1CSSL AD1PCFG')
bank(0x81060,'IEC0 IEC1 IEC2 '+' '.join('IPC'+str(j) for j in range(13)))
for j in range(7):
    REG[0x86000+64*j]='TRIS'+'ABCDEFG'[j]
    REG[0x86030+64*j]='ODC'+'ABCDEFG'[j]
bank(0x861c0,'CNCON CNEN CNPUE')
MASK=0xffffffff

class Trace:
    def __init__(self,c):
        self.reg={}
        self.events={}
        self.keys=0
        self.c=c
        for lo,hi in [(0,0x3fff),(0x5000,0x504f),(0x5200,0x524f),(0x5800,0x624f),
                      (0x7000,0x701f),(0x7050,0x705f),(0x9000,0x906f),(0xf000,0xf6ff),
                      (0x81000,0x8100f),(0x81060,0x85fff),(0x86000,0x861ff)]:
            c.u.hook_add(UC_HOOK_MEM_WRITE,self.write,begin=IO+lo,end=IO+hi)
    def write(self,u,op,a,size,v,data):
        k=a-IO
        base=k&~15
        if base not in REG:return
        shift=8*(k%4)
        bits=((1<<(8*size))-1)<<shift
        v=(v<<shift)&bits
        alias=(k>>2)&3
        known,value=self.reg.get(base,(0,0))
        if alias==0: known,value=known|bits,(value&~bits)|v
        elif alias==1: known,value=known|v,value&~v
        elif alias==2: known,value=known|v,value|v
        else: value^=v
        self.reg[base]=(known,value&known)
        if base==0xf230:
            self.keys+=1
            return
        key=(k,size,v)
        if key not in self.events:
            self.events[key]=[len(self.events),hex(u.reg_read(PC)),0]
        self.events[key][2]+=1

def run(job):
    i,name=job[:2]
    orig=configured(job,cat=True,tuner=True)
    stock=[Trace(c) for c in (orig.m,orig.p)]
    orig.advance(3000)
    auto={}
    execute=Guest.execute
    def hook(c,budget):
        auto[c.peer]=Trace(c)
        return execute(c,budget)
    with patch.object(Guest,'execute',hook):
        pair=Pair(i,cold=True,graphics=True,journal=True)
    pair.advance(600)
    rows,events,priorities,clocks=[],[],[],[]
    for cpu in (0,1):
        traces=stock[cpu],auto[cpu]
        tag=[i,name,cpu+1]
        for label,t in zip(('stock','auto'),traces):
            bits,value=t.reg.get(0xf000,(0,0))
            clocks.append(tag+[label,hex(bits),hex(value),t.keys,hex(t.c.cp[15,1])])
            for (k,size,v),(order,pc,n) in t.events.items():
                events.append(tag+[label,order,pc,REG[k&~15],hex(k),size,hex(v),n])
        for k,reg in sorted(REG.items()):
            if reg=='SYSKEY':continue
            (a,x),(b,y)=[t.reg.get(k,(0,0)) for t in traces]
            if not (a|b) and not reg.startswith('TRIS'):continue
            mask=65535 if reg.startswith('TRIS') else MASK
            a,b,x,y=[z&mask for z in (a,b,x,y)]
            rows.append(tag+[reg,hex(k),*map(hex,[a,x,b,y,(x^y)&a&b,a&~b,b&~a])])
            if reg.startswith('IPC'):
                for n in range(4):
                    vector=int(reg[3:])*4+n
                    def field(m,v):
                        m,v=m>>(8*n)&31,v>>(8*n)&31
                        return '-' if not m else f'{v>>2}.{v&3}' if m==31 else f'{v:#x}/{m:#x}'
                    if ((a|b)>>(8*n))&31:
                        priorities.append(tag+[vector,field(a,x),field(b,y)])
    return rows,events,priorities,clocks

if __name__=='__main__':
    from contextlib import ExitStack
    folder=Path(sys.argv[2])
    folder.mkdir(exist_ok=True,parents=True)
    with ExitStack() as stack,ProcessPoolExecutor(6) as pool:
        writers=[]
        for name,fields in [('registers','register address stock_mask stock_value auto_mask auto_value conflict stock_only auto_only'),
                            ('writes','source order first_pc register offset size value count'),
                            ('priority','vector stock auto'),('clock','source mask value syskey_writes ebase')]:
            f=stack.enter_context((folder/(name+'.csv')).open('w',newline=''))
            w=csv.writer(f,lineterminator='\n')
            w.writerow(('id build cpu '+fields).split())
            writers.append(w)
        for result in pool.map(run,jobs(Path(sys.argv[1]))):
            for w,data in zip(writers,result):w.writerows(data)
            print(result[0][0][0],flush=True)

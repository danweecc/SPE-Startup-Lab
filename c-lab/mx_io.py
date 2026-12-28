"""Electrical and serial fixtures for clocked replacement guests."""
from collections import deque
from reset_pads import Pads,alias
from continuous import IO


class Pins:
    def __init__(self):
        self.banks=[Pads(0xffff) for _ in range(7)]
        self.banks[1].digital=0
        self.pull=[0]*7
        self.pull[1]=0x7c00  # board keypad pull-ups
        self.owner={}
        self.conflicts=set()

    def write(self,k,v):
        if 0x9060<=k<0x9070:
            b=self.banks[1]
            b.digital=alias(b.digital,k,v)
        elif 0x86000<=k<0x861c0:
            port,reg=divmod(k-0x86000,64)
            self.banks[port].write(reg,v,0xffff,0)

    def level(self,port,pin):
        b=self.banks[port]
        mask=1<<pin
        if not b.digital&mask:return 'analog'
        return self.owner.get((port,pin),b.level(mask))

    def sample(self,port,external,contacts=()):
        b=self.banks[port]
        v=external
        if port==1 and self.pull[1]:
            v|=self.pull[1]
            for col,row in contacts:
                low=self.level(3,10+col)=='L'
                if low:
                    v&=~(1<<(10+row))
                    for other,y in contacts:
                        if y==row and self.level(3,10+other)=='H':
                            self.conflicts.add((row,col,other))
        driven=b.known & ~b.tris & ~(b.odc&b.latch)
        v=(v&~driven)|(b.latch&driven)
        for (bank,pin),level in self.owner.items():
            if port==bank and level in ('H','L'):
                v=(v&~(1<<pin))|((level=='H')<<pin)
        return v&b.digital

    def pwm(self,c):
        if not c.peer:return
        for ch in (0,1):
            base=IO+0x3000+512*ch
            key=(3,ch)
            if c.c.get(base)&32768 and c.c.get(IO+0xa00)&32768:
                period=1+c.c.get(IO+0xa20)
                self.owner[key]='H' if c.domain.pb_ticks%period<c.c.get(base+32) else 'L'
            else:self.owner.pop(key,None)


class SerialLine:
    """8N1, register-selected rate. Bad frames are discarded and counted."""
    def __init__(self,chip,ch):
        self.c=chip
        self.ch=ch
        self.base=IO+0x6000+512*ch
        self.enabled=0
        self.pending=deque()
        self.baud=0
        self.phase=self.framing=self.overrun=self.dropped=0
        self.ore=False

    def rate(self):
        c=self.c
        mode=c.c.get(self.base)
        if not mode&32768:return 0
        return c.domain.pb_hz/((4 if mode&8 else 16)*(1+(c.c.get(self.base+64)&65535)))

    def send(self,data,baud):
        if not isinstance(baud,int) or baud<=0: raise ValueError('Invalid baud')
        if self.pending and self.baud!=baud: raise ValueError('Frame already active')
        self.baud=baud
        self.pending.extend(data)

    def advance(self,wall):
        rate=self.rate()
        d=self.c.dispatch
        d.baud[self.ch]=round(rate*36e6/self.c.domain.count_hz) if rate and self.enabled&1024 else 0
        if not self.pending:return
        n,self.phase=divmod(self.phase+wall*self.baud,360000000)
        fifo=self.c.rx[self.ch]
        for _ in range(min(n,len(self.pending))):
            b=self.pending.popleft()
            if not rate or not self.enabled&4096:
                self.dropped+=1
            elif abs(rate/self.baud-1)>.04:
                self.framing+=1
            elif self.ore or len(fifo)>=8:
                self.overrun+=1
                self.ore=True
            else:fifo.append(b)
        if not self.pending:self.phase=0

"""Four virtual 32 KiB devices. Only the autonomous I2C2 bus uses this model."""
from lab import IO


class Storage:
    def __init__(self):
        # Optional wire time in CP0 ticks per SCL. A slice may spend
        # at most 500 us of bus credit. A pending action stretches until
        # later simulator time even when the guest polls repeatedly.
        self.ticks_per_bit=0
        self.due=0
        self.bits=0
        self.waits=0
        self.pending=None
        self.frame=[]
        self.ptr=0
        self.status=0
        self.blocked=False
        self.write_protected=True
        self.stuck=False
        self.byte=None

    def service(self,c):
        if self.pending and c.now>=self.pending[0]:
            _,a,data=self.pending
            for i,v in enumerate(data):
                at=(a&~63)|((a+i)&63)
                c.changes.append((c.now,hex(at),c.ee[at],v))
                c.ee[at]=v
            self.pending=None

    def access(self,c,k,rd,v):
        self.service(c)
        if self.ticks_per_bit:
            if self.due>c.now:
                if rd and k==0x5210:
                    c.c.put(IO+k,0x4000)
                    self.waits+=1
                    return
                if not rd and k in (0x5208,0x5250):
                    raise RuntimeError("I2C2 command before previous action completed")
            if not rd and k in (0x5208,0x5250):
                bits=9 if k==0x5250 else 8 if v&8 else 1
                self.due=max(self.due,c.now-18000)+bits*self.ticks_per_bit
                self.bits+=bits
        if rd:
            if k==0x5210:
                c.c.put(IO+k,self.status | (0x4000 if self.stuck else 0))
            elif k==0x5260:
                if self.byte is None:
                    raise RuntimeError("I2C2 receive before RCEN")
                c.c.put(IO+k,self.byte)
                self.byte=None
                self.status &= ~2
                c.eeops["r"]+=1
            return
        if k==0x5200:
            return
        if k==0x5204:
            c.c.put(IO+0x5200,c.c.get(IO+0x5200)&~v)
        elif k==0x5208:
            if v&3:
                self.frame=[]
                self.status=0
                self.byte=None
            if v&8:
                if not self.frame or not self.frame[0]&1 or self.status&0x8000:
                    raise RuntimeError("I2C2 read without address")
                self.byte=c.ee[self.ptr]
                self.ptr=(self.ptr&~32767)|((self.ptr+1)&32767)
                self.status|=2
            if v&4:
                if len(self.frame)>3 and not self.status&0x8000:
                    if self.write_protected:
                        raise RuntimeError("unexpected EEPROM write")
                    self.pending=(c.now+180000,self.ptr,bytes(self.frame[3:]))
                    c.eeops["pages"]+=1
                self.frame=[]
        elif k==0x5250:
            if not self.frame:
                self.blocked=(c.ee_absent or not 0xa0<=v<=0xa7 or
                              bool(self.pending and self.pending[1]>>15==(v&6)>>1))
            self.frame.append(v&255)
            self.status=0x8000 if self.blocked else 0
            if self.blocked:
                c.eeops["nack"]+=1
            elif len(self.frame)==3:
                dev,hi,lo=self.frame
                self.ptr=((dev&6)<<14)|((hi&127)<<8)|lo

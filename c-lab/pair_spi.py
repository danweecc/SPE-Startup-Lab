"""Optional synchronous framed SPI2 transport for replacement guests only."""
from collections import Counter
from continuous import IO


class PairSPI:
    def __init__(self):
        self.chips = ()
        self.stats = Counter()
        self.ticks = self.remaining = 0
        self.delay = 0
        self.tx = [None,None]
        self.overrun = [False,False]
        self.drop_next = False

    def bind(self, m, p):
        if self.chips == (m,p):
            return
        if self.remaining:
            self.stats["truncated"] += 1
        self.remaining = 0
        self.tx = [None,None]
        for i,chip in enumerate((m,p)):
            if not self.chips or chip is not self.chips[i]:
                self.overrun[i] = False
            chip.pair_spi=self
        self.chips=(m,p)

    def start(self):
        m,p=self.chips
        if self.tx[1] is None or self.remaining:
            return
        if getattr(m,'defer_start',False) or getattr(p,'defer_start',False):
            self.tx=[None,None]
            self.stats['unlocked']+=1
            return
        if p.c.get(IO+0x5a00)!=0x80008a20 or m.c.get(IO+0x5a00)!=0xc0008a00:
            raise RuntimeError("framed SPI2 register mismatch")
        self.ticks=66*(p.c.get(IO+0x5a30)+1)
        self.remaining=self.ticks+self.delay
        self.frame=(self.tx[1],self.tx[0] or 0)
        if self.tx[0] is None:
            self.stats["idle_slave"]+=1
        self.tx=[None,None]

    def advance(self, ticks, stuck=False, *, edge=False):
        if any(getattr(c,'domain',None) and c.domain.state!='running' for c in self.chips):
            if self.remaining: self.stats['clock_loss']+=1
            self.remaining=0
            self.tx=[None,None]
            return
        while self.remaining and not stuck:
            n=min(ticks,self.remaining)
            self.remaining-=n
            ticks-=n
            if self.remaining:
                return
            if self.drop_next:
                self.drop_next=False
                self.stats["lost"]+=1
            else:
                self.stats["frames"]+=1
                for i,chip in enumerate(self.chips):
                    if chip.spi or self.overrun[i] or (edge and chip.dispatch.spi_edge is not None):
                        self.overrun[i]=True
                        self.stats[f"overflow{i+1}"]+=1
                    else:
                        if edge:
                            chip.dispatch.spi_edge=self.frame[i]
                        else:
                            chip.spi.append(self.frame[i])
            self.start()
            if not ticks:
                return

    def io(self,chip,k,read,value):
        i=int(chip.peer)
        if k==0x5a10 and read:
            chip.c.put(IO+k,int(bool(chip.spi)) | (8 if self.tx[i] is None else 2)
                       | (64 if self.overrun[i] else 0) | (2048 if self.remaining else 0))
        elif k==0x5a14 and not read and value&64:
            self.overrun[i]=False
            self.stats[f"clear{i+1}"]+=1
        elif k==0x5a20 and read:
            chip.c.put(IO+k,chip.spi.popleft() if chip.spi else 0)
        elif k==0x5a20:
            if self.tx[i] is not None:
                self.stats[f"tx_full{i+1}"]+=1
            else:
                self.tx[i]=value
                if i:
                    self.start()
        else:
            return False
        return True

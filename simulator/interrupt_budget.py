"""Optional sequential stock budget. Charge complete ISRs before foreground."""
class InterruptBudget:
    def __init__(self, edge_cycles=0, entry=6):
        if edge_cycles<0 or entry<0:
            raise ValueError('negative cycle cost')
        self.edge_cycles=edge_cycles
        self.entry=entry
        self.cycles=self.irq=self.debt=self.capacity=self.starved=0
        self.charged=self.ic1=self.edges=self.credit=0

    def service(self, vector, instructions):
        charge=instructions+self.entry
        self.charged+=charge
        if vector==5:self.ic1+=charge

    def allocate(self, ticks):
        # Count is half SYSCLK. Higher priority work can span slices.
        total=ticks*2
        self.cycles+=total
        base=self.debt+self.charged
        # Optional stress case. Project additional IC1 demand onto available
        # cycles only. A single pending flag does not queue millions of ISRs.
        extra=max(0,self.edges*self.edge_cycles-self.ic1)
        cost=base+min(extra,max(0,total-base))
        free=max(0,total-cost)
        self.irq+=min(total,cost)
        self.debt=max(0,cost-total)
        self.starved+=int(not free)
        self.charged=self.ic1=self.edges=0
        # Preserve the lab's 2500 foreground units per 36000 free cycles.
        slots,self.credit=divmod(self.credit+free*2500,36000)
        self.capacity+=slots
        return slots


class CaptureBudget(InterruptBudget):
    """Stock slice cost model. Virtual IC1 services replace the coalesced IC1
    charge only. The guest still executes its real handler at scheduler boundaries.
    Time in the IC1 queue excludes higher-priority reservations.
    """
    def __init__(self, pcs, *, flash_wait=3, entry=6, redirect=2, sfr=2):
        super().__init__(entry=entry)
        if len(pcs)!=29 or any(type(n)!=int or n<0 for n in (flash_wait,entry,redirect,sfr)):
            raise ValueError('expected stock 29-instruction ISR and nonnegative costs')
        self.lines=len({p//16 for p in pcs})
        self.to_clear=len({p//16 for p in pcs[:18]})
        self.flash_wait=flash_wait
        self.cost=29+entry+redirect*2+sfr
        self.clear=18+entry+redirect+sfr
        self.now=self.free=self.cleared=0
        self.entries=self.repend=self.cold=self.transitions=0

    def allocate(self,ticks):
        total=2*ticks
        other=self.debt+self.charged-self.ic1
        self.debt=max(0,other-total)
        available=max(0,total-other)
        stop=self.now+available
        used=max(0,min(stop,self.free)-self.now)
        count=self.edges
        self.transitions+=count
        # Spread transitions evenly through the slice. A single flag merges
        # arrivals up to the clear. After clear, one service can be queued
        # even when the previous handler has not yet returned.
        j=1
        while j<=count:
            t=self.now+max(0,(j*total+count-1)//count-other)
            if t<self.cleared:
                j=((self.cleared-self.now+other-1)*count)//total+1
                continue
            start=max(self.free,t)
            self.repend+=int(t<self.free)
            cold=not self.entries or start-self.free>=128 or (j==1 and other>=128)
            self.cold+=int(cold)
            penalty=self.flash_wait if cold else 0
            self.cleared=start+self.clear+penalty*self.to_clear
            self.free=start+self.cost+penalty*self.lines
            used+=max(0,min(stop,self.free)-start)
            self.entries+=1
            j+=1
        free=max(0,available-used)
        self.now=stop
        self.cycles+=total
        self.irq+=total-free
        self.starved+=int(not free)
        slots,self.credit=divmod(self.credit+free*2500,36000)
        self.capacity+=slots
        self.charged=self.ic1=self.edges=0
        return slots

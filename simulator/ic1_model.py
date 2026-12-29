"""IC1 edge mode fixture, with a four-word FIFO and one pending interrupt bit.

The caller supplies timer timestamps. This is not a count of queued ISRs.
"""
class EdgeCapture:
    def __init__(self, show_overflow=True):
        self.show_overflow=show_overflow
        self.fifo=[]
        self.overflow=self.pending=False
        self.edges=self.dropped=self.merged=0
        self.enabled=True

    def clear_flag(self):
        self.pending=False

    def disable(self):
        self.enabled=False
        self.fifo.clear()
        self.overflow=False
        # IFS is separate. Clear it explicitly before rearming.

    def read(self):
        if not self.fifo:
            return None
        stamp=self.fifo.pop(0)
        if not self.fifo:
            self.overflow=False
        return stamp

    def batch(self,n,timestamp):
        """Accept both polarities. Only call timestamp(index) for retained words."""
        if not self.enabled or not n:
            return
        if n<0:
            raise ValueError('negative edge count')
        kept=min(4-len(self.fifo),n)
        self.fifo.extend(timestamp(i)&0xffffffff for i in range(kept))
        self.edges+=n
        self.dropped+=n-kept
        if n>kept and self.show_overflow:
            self.overflow=True
        self.merged+=n-int(not self.pending)
        self.pending=True

    def edge(self,stamp):
        self.batch(1,lambda _:stamp)

"""Read-only virtual input diagnostics. Never infers permission or RF absence."""
from continuous import IO


class InputHistory:
    def __init__(self):
        self.previous=None
        self.owner=None

    def sample(self,r):
        m=r.m
        if self.owner is not m:
            self.__init__()
            self.owner=m
        current=(r.n,not (m.lines.get(3,0)&1) and m.c.get(IO+0xc00)&0x807a==0x800a,
                 m.c.get(IO+0xc10),m.scan_log[4])
        old=self.previous
        self.previous=current
        if not old or old[0]+1!=r.n or not current[1] or not old[1] or current[2]<old[2]:
            return None
        if current[3]<=old[3] or m.report()['fault'] or r.p.report()['fault']:
            return None
        return (current[2]>old[2],m.adc[4],any(m.adc[:4]),m.port[0]&0xc000!=0xc000)


def assess(window):
    # Thresholds screen a 40 ms virtual capture, not a calibrated hardware limit.
    good=[s for s in window if s is not None]
    if len(good)<10:
        return 'insufficient samples'
    pulses=any(s[0] for s in good)
    peak=max(s[1] for s in good)
    if pulses:
        return 'both active' if peak else 'counter only'
    if peak:
        return 'envelope only or decay'
    if any(s[2] or s[3] for s in good):
        return 'other activity'
    return 'indeterminate'

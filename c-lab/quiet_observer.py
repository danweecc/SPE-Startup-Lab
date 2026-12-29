"""Offline evidence only. No connection to the transmitter permission path."""
from continuous import IO


class QuietObserver:
    def __init__(self):
        self.identity=None
        self.previous=None
        self.last_progress=None
        self.progress=None
        self.streak=0
        self.scans=None
        self.state='unknown'

    def sample(self,r,*,counter_ok=True,adc_ok=True,link_ok=True):
        # One sample per 500 us, immediately after a completed pair step.
        m,p=r.m,r.p
        identity=(m,p)
        if identity!=self.identity:
            self.__init__()
            self.identity=identity
        # Cached zero detector values cannot prove the ADC is still scanning.
        scans=tuple(m.scan_log[k] for k in range(5))
        adc_ok=adc_ok and self.scans is not None and all(
            current>last for current,last in zip(scans,self.scans))
        self.scans=scans
        progress=(m.wdt_feeds,p.wdt_feeds,r.wire.stats['frames'])
        if self.progress is None:
            self.progress=progress
        elif all(a>b for a,b in zip(progress,self.progress)):
            self.progress=progress
            self.last_progress=r.n
        healthy=(self.last_progress is not None and 0<=r.n-self.last_progress<=8 and
                 not (m.defer_start or p.defer_start or any(r.brownout) or
                      m.report()['fault'] or p.report()['fault']))
        opened=not m.lines.get(3,0)&1 and m.c.get(IO+0xc00)&0x807a==0x800a
        now=m.c.get(IO+0xc10)
        valid=opened and self.previous is not None and self.previous[0]==r.n-1 and now>=self.previous[1]
        moving=valid and now!=self.previous[1]
        self.previous=(r.n,now) if opened and counter_ok and healthy and link_ok else None
        ptt=not p.port.get(5,0)&4096 or not p.port.get(3,0)&16384
        alarm=m.port.get(0,0)&0xc000!=0xc000
        # Zero is the synthetic fixture baseline. No physical threshold implied.
        detector=any(m.adc[k] for k in (0,1,2,3,4))
        if alarm or ptt or detector or moving:
            self.state='activity'
        elif not (healthy and valid and counter_ok and adc_ok and link_ok):
            self.state='unknown'
        else:
            self.streak+=1
            self.state='quiet evidence' if self.streak>=2 else 'qualifying'
            return self.state
        self.streak=0
        return self.state

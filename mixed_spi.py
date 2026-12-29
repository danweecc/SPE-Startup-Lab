"""RX-only interoperation bench. Clock and data come from the two selected cores."""
import struct
from collections import Counter,deque
from types import SimpleNamespace
from continuous import IO
from lab import Device
from rx28 import seed_board
from plant import Plant,Drive
from connectors import Connectors
from meter import Divider
from pair_spi import PairSPI
from web_bench import MATRIX


class MonitorWire(PairSPI):
    def start(self):
        # CPU2 is the only clock source. Commit once at the slice boundary.
        pass

    def exchange(self,r):
        m,p=r.m,r.p
        side=r.replacement
        master=p.pending if side==1 else self.tx[1]
        if master is None:return
        slave=(self.tx[0] or 0) if side==1 else m.latch
        if side==1:p.pending=None
        self.tx=[None,None]
        if not r.link:return
        if not all(c.c.get(IO+0x5a00)&32768 for c in (m,p)):return
        r.n+=1
        for i,(c,word) in enumerate(((m,master),(p,slave))):
            if c.spi:
                self.stats['overrun']+=1
                c.spi.clear()
            c.spi.append(word)
            if i+1!=side:c.flag(0x81040,128)
            if word:
                self.stats[(2-i,word>>26)]+=1
                r.latest[(2-i,word>>26)]=word&0x3ffffff
                r.trace.append((r.time,2-i,word))
                if r.probe:r.probe.receive(r.time,2-i,word)
        if side==2 and master>>26==7:m.last_remote=(r.time,(master>>4)&1)


class MixedRig:
    """Two actual processor applications, no proxy-generated SPI replies."""
    def __init__(self,job,replacement,graphics,ee=None):
        self.replacement=replacement
        self.graphics=graphics
        self.job=job
        self.images=job[2:]
        self.n=self.time=self.release=self.ptt=0
        self.delta=18000
        self.link=True
        self.fan_mask=15
        self.probe=None
        self.trace=deque(maxlen=128)
        self.latest={}
        self.board=SimpleNamespace(live=True,faults=set(),remote=False,amps=None,vout=0,alc=None,pa_model=None)
        self.plant=Plant()
        self.plant.drive=Drive(1,7140,5,12)
        self.plant.state="Mixed SPI · receive only"
        self.plant.loads.route=(1,0,1)
        self.plant.loads.valid=True
        self.io=Connectors(self)
        self.divider=Divider()
        self.m=self.chip(0)
        self.p=self.chip(1)
        if replacement==2:
            base=self.images[0].index(bytes.fromhex('00380034002c001c'))+104
            self.keys={self.images[0][base-32*j+i]&31:(j,i) for j in range(4) for i in range(32) if self.images[0][base-32*j+i]}
            seed_board(self,*job[:2],tuner=True)
        else:
            from auto_board import board
            self.m.ee[:]=board(job[0]).fixture()
            self.keys={k:(j,row.index(k)) for j,row in enumerate(MATRIX) for k in row if k}
        if ee is not None:self.m.ee[:]=ee
        from buzzer import Buzzer
        self.buzzer=Buzzer()
        self.wire=MonitorWire()
        self.wire.bind(self.m,self.p)
        self.setptt(0)

    def chip(self,i):
        from run import Core
        from settings import layout
        from build import readback
        idx,name=self.job[:2]
        family=int(name[-1])
        buf=self.images[i]
        if self.replacement==i+1:
            expected=readback('2auto' if i else '1graphic' if self.graphics else '1auto')
            if buf!=expected:raise ValueError('Re-stage the current approved AUTO image')
            data=bytearray(buf)
            struct.pack_into('<5I',data,0x1f00,*((0x53504332,idx,int(not(layout(idx)&255)),family,32) if i else (0x53504331,idx,0,31,0)))
            struct.pack_into('<I',data,0x1f18,0x53504d31)
            c=Core(bytes(data),i,0,strict=bool(i))
            from build import image_file,ELFFile
            with image_file('2auto' if i else '1graphic' if self.graphics else '1auto').open('rb') as f:
                sym=ELFFile(f).get_section_by_name('.symtab').get_symbol_by_name('stock_rx')
                self.audit_addr=(sym[0]['st_value'] & 0x1fffffff) if sym else None
            if not i:
                c.panel_contacts=()
                c.pot_bus=True
                c.storage.write_protected=True
                if self.graphics:
                    from panel_bus import PanelBus
                    c.panel_bus=PanelBus(c)
        else:
            c=Device(buf,i)
        if i:
            c.port.update({0:1,3:16384,5:4096,6:32768})
            c.adc[0]=c.adc[8]=75
            c.adc[1:3]=[0,512 if family>=4 else 0]
            if family==1:
                from analog_rf import adc
                c.adc[3:6]=[adc(12*4.99/19.99)]*2+[adc(5*4.99/8.31)]
        else:
            c.port.update({0:0xc001,5:4096})
            c.key=None
            c.adc[5]=75
            c.adc[0]=c.adc[2]=c.adc[6]=0
        return c

    def reset_cpu(self,i):
        c=self.chip(i)
        if i:self.p=c
        else:
            c.ee[:]=self.m.ee
            self.m=c
        self.wire.bind(self.m,self.p)
        self.setptt(self.ptt)
        self.latest.clear()

    def setptt(self,value):
        self.ptt=value
        for port,bit,mask in ((5,4096,1),(3,16384,2)):
            self.p.port[port]=(self.p.port.get(port,0)&~bit)|(0 if value&mask else bit)

    def press(self,k,hold=None):
        if k in (9,13):raise ValueError('Mixed firmware is receive-only')
        if self.replacement==1:
            self.m.panel_contacts=[self.keys[k]]
            self.m.key=k
        else:self.m.key=self.keys[k]
        self.release=self.time+(hold or (20 if self.replacement==1 else 125))

    def step(self):
        m,p=self.m,self.p
        if m.key and self.time>=self.release:
            m.key=None
            m.panel_contacts=()
            m.port[1]=0x7c00
        if self.replacement==1:self.divider.step(self,self.plant.drive.khz)
        elif int(self.time*2)%20==0:
            for j in range(4):
                if self.fan_mask&(1<<j):p.tach_edge(j,self.time)
        m.step(self.delta)
        p.step(self.delta)
        self.time+=.5
        self.wire.exchange(self)
        if self.replacement==2:self.buzzer.sample(self)
        if self.probe:self.probe.tick(self)
        c=(m,p)[self.replacement-1]
        if c.dispatch.watchdog or c.c.get(0x118):raise RuntimeError("Mixed guest stopped")

    def summary(self):
        c=(self.m,self.p)[self.replacement-1]
        audit=list(struct.unpack('<16I',c.u.mem_read(self.audit_addr,64))) if self.audit_addr else []
        return dict(audit=audit,rail=self.probe.snapshot() if self.probe else None,connected=self.link,tach=self.fan_mask,
                    rf0=self.p.lines.get(5,0)&1,mask=self.p.lines.get(1,0)>>14&3,
                    replacement=self.replacement,frames=self.n,overruns=self.wire.stats['overrun'],
                    types={f'{i}/{k}':self.wire.stats[i,k] for i,k in self.latest},
                    latest={f'{i}/{k}':v for (i,k),v in self.latest.items()},
                    received=c.report()['received'],fault=c.report()['fault'])

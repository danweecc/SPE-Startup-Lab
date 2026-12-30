"""Offline, no Unified controller, no dashboard, no private memory."""
import struct, secrets
from settings import Core, readback, catalog, layout
from auto_board import board
from pair_spi import PairSPI
from lab import IO


class Pair:
    @classmethod
    def from_stock(cls, applications, eeprom):
        """Infer a virtual profile for an offline read-only cold boot."""
        from auto_board import stock_candidates
        snapshot = bytes(eeprom)
        choices = stock_candidates(applications, snapshot)
        if len(choices) != 1:
            raise ValueError("No unique AUTO profile for this stock pair and identity")
        return cls(choices[0].index, cold=True, readonly_image=snapshot)

    def __init__(self,i,page_test=False,*,journal=False,restart=None,seeds=None,cat_power=False,radio_modes=(0,0),cold=False,store=None,graphics=False,dark=False,clocks=None,events=False,rf_pickup=False,independent_rf=False,images=None,raw_bridge=False,readonly_image=None,register_timing=False):
        from oscillator import domains
        self.clocks=domains(clocks) if clocks is not None else None
        self.supply_mv=[3300,3300]
        self.brownout=[False,False]
        self.events=events
        if events and not self.clocks: raise ValueError("Event scheduling requires clocks")
        if register_timing and not events:
            raise ValueError("Register timing requires the clocked event scheduler")
        if self.clocks:
            for domain in self.clocks:
                domain.register_timing = register_timing
            cold=True
        if (graphics and page_test) or (dark and not graphics):
            raise ValueError("Invalid graphical profile")
        self.graphics=graphics
        self.tach_mask=15
        self.store=store
        if store and store.identity[1]!=i: raise ValueError("Wrong profile")
        self.profile=board(i)
        self.base=self.profile.fixture()
        if readonly_image is not None:
            if (journal or page_test or store or restart is not None or
                    len(readonly_image) != len(self.base)):
                raise ValueError("Read-only image requires a complete, isolated EEPROM")
            self.base = bytes(readonly_image)
        if journal:
            assert not page_test
            if restart is None:
                self.base=self.base[:0xc000]+bytes([255])*0x2900+self.base[0xe900:]
            else:
                self.base=bytes(restart)
        self.family=int(catalog()[i]["name"][-1])
        a=bytearray(readback("1graphic" if graphics else "1auto"))
        b=bytearray(readback("2auto"))
        if page_test:
            a=bytearray(readback("1page"))
        if images is not None:
            if page_test or len(images)!=2 or images[0]!=a or images[1]!=b:
                raise ValueError("AUTO image differs from approved CPU build")
            a,b=map(bytearray,images)
        struct.pack_into("<II",a,0x1f00,0x53504331,i)
        if journal:
            struct.pack_into("<I",a,0x1f08,0x4a4e4c31)
        if seeds is None:
            seeds=(secrets.randbelow(0xffffffff)+1,secrets.randbelow(0xffffffff)+1)
        if len(seeds)!=2 or not all(0<x<=0xffffffff for x in seeds):
            raise ValueError("Expected two nonzero session identifiers")
        struct.pack_into("<I",a,0x1f0c,seeds[0])
        if len(radio_modes)!=2 or any(v not in range(5) for v in radio_modes):
            raise ValueError("invalid radio modes")
        struct.pack_into("<I",a,0x1f10,int(bool(cat_power))|radio_modes[0]<<1|radio_modes[1]<<4|int(bool(dark))<<7|int(bool(rf_pickup))<<8|int(bool(raw_bridge))<<9|int(readonly_image is not None)<<10|int(bool(independent_rf))<<11)
        struct.pack_into("<5I",b,0x1f00,0x53504332,i,int(not(layout(i)&255)),self.family,seeds[1])
        self.images=(bytes(a),bytes(b))
        def primary(m):
            m.port.update({0:0xC001,5:4096})
            m.storage.write_protected=not (page_test or journal)
            m.panel_contacts=()
            if graphics:
                from panel_bus import PanelBus
                m.panel_bus=PanelBus(m)
            m.pot_bus=True
            m.ee[:]=self.base
            m.adc[5]=75
            m.adc[0]=m.adc[2]=m.adc[6]=0

        def secondary(p):
            p.port.update({0:1,3:0x4000,5:4096})
            p.adc[0]=p.adc[8]=75
            if self.family==1:
                from analog_rf import adc
                p.adc[3:6]=[adc(12*4.99/19.99)]*2+[adc(5*4.99/8.31)]
            p.adc[1:3]=[0,512 if self.family in (4,5) else 0]

        m=self.m=Core(store.boot(a) if store else bytes(a),0,0,attach=primary if cold else None,domain=self.clocks[0] if self.clocks else None)
        p=self.p=Core(bytes(b),1,0,strict=True,attach=secondary if cold else None,domain=self.clocks[1] if self.clocks else None)
        assert m.autonomous and p.autonomous
        if not cold:
            primary(m)
            secondary(p)
        if store:
            from restart_store import RecordingSPI
            self.wire=RecordingSPI(store)
        else:
            self.wire=PairSPI()
        self.wire.bind(m,p)
        from meter import Divider
        self.divider=Divider()
        self.delta=18000
        self.frequency_khz=0 if rf_pickup else 7100
        self.n=0
        assert all(c.defer_start or c.wdt_period for c in (m,p))

    def get(self,k):
        return self.m.c.get(0x6040+4*(k if k<277 else k-928+277))

    def rail(self,side,mv,*,trip=2500,release=2800):
        """Illustrative local logic rail, independently powered peripherals.
        Hold the MCU in reset until voltage recovers and its PLL relocks.
        Thresholds are fault injection inputs, not measured BOR settings.
        """
        if (not self.clocks or side not in (1,2) or not 0<=mv<=3600
                or not 0<trip<release<=3600):
            raise ValueError("Expected clocked CPU and bounded rail in mV")
        i=side-1
        d=self.clocks[i]
        self.supply_mv[i]=mv
        if mv<trip:
            self.brownout[i]=True
            d.powered=False
            d.advance(0)
            self.wire.advance(0)
        elif mv>=release:
            d.powered=True

    def pad(self,side,port,bit):
        if not self.clocks or side not in (1,2):raise ValueError(side)
        i=side-1
        c=(self.m,self.p)[i]
        if self.brownout[i] or c.defer_start:return 'Z'
        return c.gpio.level(port,bit)

    def comparator_counts(self):
        """Foreground drive, SWR and repeat records. None until initialized."""
        a,b,c,magic=struct.unpack('<4I',self.m.u.mem_read(0xb0,16))
        return (a,b,c) if magic==0x54524950 else None

    def reset_cpu(self,side,*,independent=False):
        """Reset one core after watchdog expiry or an injected power loss. The SPI bus and external devices survive."""
        if side not in (1,2):
            raise ValueError(side)
        old=(self.m,self.p)[side-1]
        if not independent and not old.dispatch.watchdog:
            raise RuntimeError("watchdog has not expired")
        retained=None if independent else bytes(old.u.mem_read(0x80,44))
        image=self.images[side-1]
        if side==1 and self.store:
            self.store.save_counters(self.comparator_counts())
            image=self.store.boot(image)
        if self.clocks and old.domain.state!='running':
            raise RuntimeError("Wait for oscillator lock before reset")
        c=Core(image,side-1,0,strict=side==2,domain=old.domain,
               retained=retained,wdt_reset=not independent)
        if c.defer_start: c.start_locked()
        c.port.update(old.port)
        c.adc[:]=old.adc
        if side==1:
            c.panel_contacts=old.panel_contacts
            if self.graphics:
                from panel_bus import PanelBus
                c.panel_bus=PanelBus(c)
            c.pot_bus=True
            c.i2c=old.i2c
            c.pots=old.pots
            c.ee=old.ee
            c.storage.write_protected=old.storage.write_protected
            c.storage.ticks_per_bit=old.storage.ticks_per_bit
            c.storage.stuck=old.storage.stuck
            c.ee_absent=old.ee_absent
            if old.storage.pending:
                due,a,data=old.storage.pending
                c.storage.pending=(max(0,due-old.now),a,data)
            self.m=c
        else:
            self.p=c
        self.wire.bind(self.m,self.p)
        assert c.wdt_period

    def advance(self,steps,*,quantum_us=500,stimulus=None,recover=False):
        if not isinstance(quantum_us,int) or quantum_us<1 or 500%quantum_us:
            raise ValueError("quantum must divide 500 microseconds")
        self.delta=36*quantum_us
        for _ in range(steps):
            self.n+=1
            for us in range(0,500,quantum_us):
                self.time=(self.n-1)/2+us/1000
                if self.clocks:
                    if self.events:
                        self.event_slice((self.n-1)*500+us,stimulus,recover)
                    else:
                        self.clock_step((self.n-1)*500+us,stimulus,recover)
                    continue
                if stimulus:
                    stimulus(self,(self.n-1)*500+us)
                self.divider.step(self,self.frequency_khz)
                if not us and self.n%20==1:
                    for j in range(4):
                        if self.tach_mask&(1<<j): self.p.tach_edge(j,self.n/2)
                self.wire.advance(self.delta)
                for side,c in enumerate((self.m,self.p),1):
                    c.step(self.delta)
                    if c.dispatch.watchdog and recover:
                        self.reset_cpu(side)
                    else:
                        assert not c.c.get(0x118) and not c.dispatch.watchdog

        if self.store:
            self.store.save_counters(self.comparator_counts())

    def event_slice(self,us,stimulus,recover):
        outer=left=self.delta
        # Plant callbacks integrate a whole requested slice (r.delta).
        # Running one callback with a shortened first event would lose time.
        if stimulus and not any(self.brownout) and not (self.m.defer_start or self.p.defer_start):
            stimulus(self,us)
        while left:
            span=left
            for c,d in zip((self.m,self.p),self.clocks):
                if not d.present or not d.powered: continue
                if d.state!='running':
                    ready=(d.config.start_us+d.config.lock_us)*36-d.age
                    if ready>0: span=min(span,ready)
                elif not c.dispatch.watchdog:
                    due=(c.cp[11,0]-c.cp[9,0])&0xffffffff
                    if due: span=min(span,d.until(due))
            master=self.clocks[1]
            if self.wire.remaining and master.present:
                span=min(span,master.until(self.wire.remaining,peripheral=True))
            self.delta=span
            first=left==outer
            self.clock_step(us if first else -1,None,recover)
            left-=span
        self.delta=outer

    def clock_step(self,us,stimulus,recover):
        chips=self.m,self.p
        ticks=[d.advance(self.delta) for d in self.clocks]
        for i,d in enumerate(self.clocks):
            if self.brownout[i] and d.state=='running':
                if not chips[i].defer_start:self.reset_cpu(i+1,independent=True)
                self.brownout[i]=False
        chips=self.m,self.p
        for i,(c,d) in enumerate(zip(chips,self.clocks)):
            if self.brownout[i]:continue
            if c.defer_start and d.state=='running':
                c.start_locked()
            if not c.defer_start:
                d.pb_div=1<<((c.c.get(IO+0xf000)>>19)&3)
                c.gpio.pwm(c)
        if stimulus and not any(self.brownout) and not any(c.defer_start for c in chips):
            stimulus(self,us)
        if not self.brownout[0] and not self.m.defer_start:
            self.divider.step(self,self.frequency_khz)
        if us%10000==0 and not self.brownout[1] and not self.p.defer_start:
            for j in range(4):
                if self.tach_mask&(1<<j):self.p.tach_edge(j,self.clocks[1].pb_ticks/36000)
        # CPU1 may service the preceding word before the in-flight SPI
        # transfer ends. Ordering by wall slice alone causes false overruns.
        early=early_wall=0
        if not self.events and self.wire.remaining and ticks[0][0] and ticks[1][1]:
            due=(self.m.cp[11,0]-self.m.cp[9,0])&0xffffffff
            if (0<due<=ticks[0][0] and
                due*self.clocks[1].pb_hz < self.wire.remaining*self.clocks[0].count_hz):
                early=due
                early_wall=round(self.delta*due/ticks[0][0])
                self.m.step(due,wall=early_wall)
        if self.events:
            # Deliver the RX interrupt at the final PBCLK edge. Do not
            # expose the received word to earlier UART or ADC service.
            self.wire.advance(ticks[1][1],edge=True)
        else:
            self.wire.advance(ticks[1][1])
        for side,(c,(count,pb)) in enumerate(zip(chips,ticks),1):
            if self.brownout[side-1] or c.defer_start: continue
            for line in c.serial: line.advance(self.delta)
            if side==1:
                c.step(count-early,wall=self.delta-early_wall)
            else:
                c.step(count,wall=self.delta)
            if c.dispatch.watchdog and recover and count:
                self.reset_cpu(side)
            elif c.dispatch.watchdog and not recover:
                # Frozen processors cannot service the independent watchdog.
                continue
            else:
                assert not c.c.get(0x118)

    def send(self,data):
        if self.clocks: self.m.serial[1].send(data,115200)
        else: self.m.rx[1].extend(data)

    def step(self):
        self.advance(1)

    def key(self,k):
        self.send([85,85,85,1,k,k])

    def contacts(self):
        return (self.m.i2c.word(33)>>7&1)|((self.m.lines[3]>>6&1)<<1)

    def trace(self,steps):
        last=None
        changes=[]
        for _ in range(steps):
            self.advance(1)
            state=(self.contacts(),self.m.lines[5]>>1&1,self.p.lines[1]>>14&3)
            if state!=last:
                changes.append((self.n,*state))
                last=state
        return changes


def trial(i,side=1):
    r=Pair(i)
    m,p,g=r.m,r.p,r.get
    r.advance(320)
    assert g(943) and g(38) and g(110)==1 and g(1)==7100, (i,m.report(),p.report(),g(110))
    assert set(m.scan_log)=={0,1,2,3,4,5,8} and set(p.scan_log)==({0,1,2,3,4,5,8} if r.family==1 else {0,1,2,8})
    assert m.eeops["r"] and m.lines[6]&3==2
    if side==2:
        r.key(1)
        r.advance(320)
        assert g(41)==1 and m.lines[6]&3==1 and m.lines[3]&128,(i,g(41),m.lines)
    r.key(13)
    r.advance(30)
    level=g(960)
    assert level in (1,2,3), (i,g(110),level)
    targets=((300,350,480),(360,441,503),(320,380,480))
    volts=targets[min(2,r.family-1)][level-1]
    p.adc[1]=round(volts/0.782)
    r.advance(200)
    assert g(1004)==level and g(110)==2,(i,m.report(),p.report(),g(1004))
    def sequence(tr,expected):
        seq=[]
        for t,coils,bias,mask in tr:
            if not seq or coils!=seq[-1]:
                seq.append(coils)
                if len(seq)>1:
                    assert bias and mask==3,(i,tr)
            if len(seq)>1 and not bias:
                assert seq==[0,1,3]
            if not bias:
                assert coils==3 and mask in (side,3),(i,tr)
        assert seq==expected,(i,tr)
        changed=[b[0] for a,b in zip(tr,tr[1:]) if a[1]!=b[1]]
        assert changed[1]-changed[0]>=26,(i,tr)
    def key():
        p.port[5 if side==1 else 3]=0
        tr=r.trace(140)
        sequence(tr,[0,1,3])
        bias_on=next(t for t,k,b,mask in tr if not b)
        release=next(t for t,k,b,mask in tr if mask!=3)
        assert release-bias_on>=6,(i,tr)
        assert tr[-1][2:]==(0,side) and g(110)==3,(i,tr,g(110),m.report(),p.report())
        return tr
    up=key()
    # Keep input drive present for 50 ms after PTT drops. Never infer
    # quiet from the bias command or CPU2 inhibit mask.
    m.adc[4]=120
    r.advance(20)
    assert g(151) and r.contacts()==3
    p.port[5]=4096
    p.port[3]=0x4000
    held=r.trace(100)
    assert all(k==3 for _,k,_,_ in held) and held[-1][2:]==(1,3)
    m.adc[4]=0
    down=r.trace(130)
    sequence(down,[3,1,0])
    assert g(110)==2 and not m.report()["fault"] and not p.report()["fault"]
    key()
    m.port[0]&=~0x4000
    trip=r.trace(65)
    sequence(trip,[3,1,0])
    assert m.report()["fault"]&8 and m.lines[6]&3==3
    assert not m.changes and bytes(m.ee)==r.base and not p.changes
    for c in m,p:
        # The local state ends below 0x6640. Detect stack encroachment.
        assert bytes(c.u.mem_read(0x6640,64))==bytes([0xa5])*64
        assert c.wdt_feeds==r.n and c.dispatch.stats["work"]==0
    return [i,catalog()[i]["name"],side,m.eeops["r"],m.wdt_feeds,p.wdt_feeds,r.wire.stats["frames"],volts,
            *[" ".join(f"{(t-v[0][0])/2:g}/{k}/{b}/{mask}" for t,k,b,mask in v) for v in (up,held,down,trip)]]


if __name__=="__main__":
    import csv,sys
    from concurrent.futures import ProcessPoolExecutor
    with ProcessPoolExecutor(8) as pool, open(sys.argv[1],"w",newline="") as f:
        out=csv.writer(f,lineterminator="\n")
        out.writerow("profile build input reads cpu1_feeds cpu2_feeds frames target_dV key held_drive quiet trip".split())
        for row in pool.map(trial,list(range(37))*2,[1]*37+[2]*37):
            print(*row[:7],flush=True)
            out.writerow(row)

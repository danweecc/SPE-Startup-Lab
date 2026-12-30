"""Browser adapter for Startup Lab. Virtual inputs only."""
from contextlib import nullcontext
from collections import deque
import os
import argparse
import base64
import json
import secrets
import sys
import threading
import time
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "simulator"))
from flash import Pair, profile, catalog, stock_catalog, seed_display
from web_bench import AutoRig, Slot, guest, uploaded, program, instrumentation, image_snapshot, FAULTS
from web_worker import Worker
from bridge import SerialBridges, CHANNELS
from rear import endpoints, signals
import web_state
from web_builds import versions,selected,BUNDLED,pickup_available
from plant import swr
from web_rf import FrontEnd, Load
from rx28 import configured
from timeline import apply
from sweep import Sweep

# Reference gains are ceilings except the inferred unpadded 1.3K path.
PA_GAINS = {1: {"Rated": 14.5}, 2: {"Standard / EU (estimate)": 23, "FCC": 15},
            3: {"Rated": 15}, 4: {"Rated": 15}, 5: {"Rated": 15}}

MODELS = ["", "2K-FA", "1.3K-FA", "1.5K-FA", "1.5K-FA Taurus", "1K-FA Taurus"]
ASSETS = {"/": ("index.html","text/html"), "/style.css": ("style.css","text/css"),
          "/instruments.js": ("instruments.js","text/javascript"), "/audio.js": ("audio.js","text/javascript"), "/vector.js": ("vector.js","text/javascript"), "/compare.js": ("compare.js","text/javascript"), "/bench.js": ("bench.js","text/javascript"), "/app.js": ("app.js","text/javascript")}


for clip in ("key","release","band","band-release","atu-a","atu-b","power-on","power-off","buzzer","fan"):
    ASSETS[f"/sounds/{clip}.wav"]=(f"sounds/{clip}.wav","audio/wav")


def number(v,lo,hi):
    if type(v) not in (int,float) or not lo <= v <= hi:
        raise ValueError("Control outside simulator limits")
    return v


class Lab:
    def __init__(self):
        self.lock = threading.Lock()
        self.touched = time.monotonic()
        self.interrupted=None
        self.slots={}
        self.active={}
        self.backup=None
        self.r = None
        self.running = False
        self.cables=[True,True,False,False,False,False]
        self.generation=0
        self.tcp=None

    def close_tcp(self):
        if self.tcp:
            self.tcp.close()
            self.tcp=None
            if getattr(self.r,"pickup",None):
                self.r.pickup.external.clear()

    @staticmethod
    def tcp_input(r, name, data):
        peer=name in ("CAT1","CAT2")
        channel=CHANNELS[name]
        if isinstance(r,AutoRig):
            (r.p if peer else r.m).rx[channel].extend(data)
        else:
            r.send(data,channel,peer,remote=name=="REMOTE")

    def handle(self,d,raw,side,name):
        with selected(self.active):
            if raw is None:return self.command(d)
            if side:
                if side not in (1,2):raise ValueError("Invalid CPU slot")
                self.slots[side]=uploaded(side,raw,name)
                return self.manager(dict(op="slots"))
            self.install(raw,name,d.get("target"),off=d.get("off",False))
            return self.snapshot()

    @staticmethod
    def target_info(name,default):
        if not name:return default
        target=next((x for x in stock_catalog() if x["name"]==name),None)
        if not target:raise ValueError("Unknown virtual board profile")
        return target

    def install(self,raw,filename,target=None,*,off=False):
        info=profile(raw,filename)
        if info is None:
            raise ValueError("Unrecognised image. Choose an unmodified package from the supported list.")
        board=self.target_info(target,info)
        images=Pair().install(raw)
        self.boot((board['id'],board['name'],*images),off=off)
        self.slots={j:Slot(j,info['name'],images[j-1],info) for j in (1,2)}
        self.active=self.slots.copy()
        self.interrupted=None
        self.backup=None

    def manager(self,d):
        op=d['op']
        if op=='stage':
            side=int(number(d['side'],1,2))
            self.slots[side]=guest(side,d['variant'],version=d.get('version','current'))
        if op=='discard':
            self.slots=self.active.copy()
        result=dict(slots=[s.summary() for s in self.slots.values()])
        if op in ('cycle','recover'):
            if not self.interrupted:raise ValueError('No interrupted installation in this tab')
            if op=='cycle':return self.interrupted.cycle()
            self.slots=self.interrupted.slots.copy()
            result['slots']=[s.summary() for s in self.slots.values()]
        if op in ('program','recover'):
            a,b=self.slots.get(1),self.slots.get(2)
            previous=tuple(self.active[i].image for i in (1,2)) if self.active else (None,None)
            if op=='recover':
                previous=self.interrupted.banks
                d.update(self.cut_settings)
            pickup=d.get("pickup",False)
            if type(pickup) is not bool or (pickup and not all(
                    slot and not slot.stock and slot.version==a.version for slot in (a,b))):
                raise ValueError("RF pickup requires matching AUTO processors")
            if pickup and not pickup_available(a.name,a.version):
                raise ValueError("Choose bundled AUTO or rebuild local AUTO with the RF interlock")
            target=d.get("target")
            if target and a and b and (not a.stock or not b.stock):
                raise ValueError("Manual stock target requires two stock images. Choose Automatic for AUTO or mixed pairs.")
            self.target_info(target,None)
            if a and b and bool(a.stock)!=bool(b.stock) and (a.stock or b.stock).get("stock_only"):
                raise ValueError("This profile supports stock processors only")
            def capture(pair,targets,slots):
                from web_recovery import Interrupted
                self.interrupted=Interrupted(pair,targets,slots)
                self.cut_settings=dict(pickup=pickup,off=d.get("off",False),target=target,profile=d.get('profile'),keep=d.get('keep',False))
            report=program(self.slots,previous,int(d.get('cut',0)),on_cut=capture)
            result['flash']=report
            if report['complete']:
                info=a.stock or b.stock or next((x for x in catalog() if x['name']==d['profile']),None)
                if not info:raise ValueError('Select an AUTO board profile')
                info=self.target_info(target,info)
                job=(info['id'],info['name'],a.image,b.image)
                variant=(None if a.stock else a.name) if bool(a.stock)==bool(b.stock) else ('mixed2' if a.stock else 'mixed1-'+a.name)
                keep=d.get('keep')
                if keep and (not self.r or job[:2]!=self.job[:2] or bool(a.stock)!=bool(self.active[1].stock) or bool(b.stock)!=bool(self.active[2].stock)):
                    raise ValueError('Keep EEPROM requires the same profile and firmware type')
                with selected(self.slots):self.boot(job,bytes(self.r.m.ee) if keep else None,variant,off=d.get("off",False),pickup=pickup)
                self.interrupted=None
                if not keep:self.backup=None
                self.active=self.slots.copy()
                result['state']=self.snapshot()
        return result

    def boot(self,job,ee=None,variant=None,*,off=False,keep_loads=False,pickup=False):
        previous_pickup=getattr(self.r,"pickup",None) if keep_loads else None
        if variant and variant.startswith('mixed'):
            from mixed_spi import MixedRig
            r=MixedRig(job,int(variant[5]),variant.endswith('graphic.elf'),ee)
        else:
            r=AutoRig(job,variant=='cpu1graphic.elf',ee,pickup or previous_pickup is not None) if variant else configured(job,tuner=True)
        if previous_pickup: r.pickup.settings=previous_pickup.settings.copy()
        if ee is not None:
            r.m.ee[:]=ee
        elif variant in (None,"mixed2"):
            seed_display(r.m.ee,job[2])
        if not variant:
            # Use the measured reference conversion for this stock CPU1.
            # This changes detector input, never the firmware or its EEPROM.
            apply(r,'load',[[1000,0,0],[60000,0,0]],7140,5)
            r.plant.calibrated=True
            from relay_bank import Contacts
            r.plant.tuner_contacts=Contacts()
            r.plant.bridge_trim=getattr(self.r.plant,"bridge_trim",True) if keep_loads else True
            if keep_loads:
                r.plant.rf_response(self.r.plant.response_mode)
            r.board.analog=True
            r.board.limit=100  # avoid clipping the 2 kW fixture at 660 W
            r.board.comparators.sense_swr=False
            # When the peer comes from another revision, keep the selected
            # main application's wiring profile without changing its peer.
            board=self.target_info(job[1],None)
            r.wiring_target=(*[i['sha'] for i in board['images']],job[1])
        # The cable fixture survives processor and front-panel power cycles.
        # Drive active-low RG15 before either stock guest gets a clock.
        if not variant:
            r.board.schematic=True
            r.io.level[:6]=self.cables
            r.io.refresh()
        else:
            r.io.level[:2]=self.cables[:2]
        self.spike=None
        self.drive_seen=False
        self.key_sequence=None
        self.generation+=1
        self.sp_request=None
        self.forward=deque(maxlen=1000)  # 500 ms of half-millisecond samples
        self.clicks=deque(maxlen=128)
        self.click_count=0
        self.relay_word=self.relay_outputs(r,job[1].endswith(".pk1"))
        self.tones=[]
        self.pitch=0
        self.tone_start=0
        choices=PA_GAINS[int(job[1][-1])]
        r.board.pa_version=getattr(self,"region",None) if getattr(self,"region",None) in choices else next(iter(choices))
        r.board.gain_db=choices[r.board.pa_version]
        r.board.front=FrontEnd(int(job[1][-1]))
        r.plant.drive.enabled=False
        # Restart the processors without unplugging the virtual antennas.
        # Retain the generator frequency for sweep lookup, never its RF enable.
        if keep_loads:
            r.plant.loads.profiles=self.r.plant.loads.profiles.copy()
            r.plant.drive.khz=self.r.plant.drive.khz
            r.plant.loads.last=None
            r.setptt(0)
        else:
            r.plant.loads.profiles={n:Load(50,0) for n in range(1,7)}
        if variant and variant!='mixed2':
            r.operating_address=web_state.locate(variant.endswith("graphic.elf"))
            r.derate_address=web_state.locate(variant.endswith("graphic.elf"),"derate_reason",4)
            r.page_address=web_state.locate(variant.endswith("graphic.elf"),"display_page",4)
        if keep_loads and not hasattr(r,'replacement'):
            prev=self.r.plant
            r.plant.temp=prev.temp
            r.plant.junction=prev.junction
            r.plant.airflow=prev.airflow
            r.plant.variable_pa=prev.variable_pa
            r.plant.ramp_drive=prev.ramp_drive
            r.plant.ambient=prev.ambient
        self.stock_trace=deque(maxlen=200)
        self.stock_active=False
        self.close_tcp()
        self.variant=variant
        self.r,self.job,self.running=r,job,True
        if not keep_loads:self.sweeps={}
        self.pending=[]
        self.tune_ready=0
        if off:
            r.plant.loads.route=(1,0,1)
            r.plant.loads.valid=False
            r.board.live=self.running=False
        else:
            self.advance(5)
        self.t0=time.monotonic()

    @staticmethod
    def relay_outputs(r,two):
        # CPU1 C/ANT, L/K_OUT/C_IN/C_OUT, filter select and K_IN/IN1_2.
        # Count a 2K decoder change as one command, not three binary coils.
        a=r.m.i2c.word(32)
        b=r.m.i2c.word(33)
        filters=(1<<((b>>10)&7)) if two else r.m.i2c.word(34)
        return a|((b&1023)<<16)|(filters<<26)|((r.m.lines.get(3,0)&192)<<36)

    def sequence_drive(self,r):
        # Routing uses either the reference oscillator or the pickup fixture CAT feed.
        # Wait for the guest to finish routing, then key, then wait for
        # actual release. Never force a relay or write the guest state.
        seq=self.key_sequence
        d=r.plant.drive
        g=r.g
        mode=g.get(110)
        if r.time>=seq["deadline"] or not r.board.live or mode in (5,6):
            self.key_sequence=None
            r.setptt(0)
            d.enabled=False
            return
        if not r.ptt:
            ready=(mode in (1,2) and g.get(108)==d.khz and not g.get(130)
                   and not g.get(151) and (mode==1 or g.get(1000)==3))
            if not ready:
                seq["since"]=r.time
                return
            if r.time-seq["since"]<20:return
            seq["operate"]=mode==2
            r.setptt(d.port)
            return
        if seq["operate"] and not (mode==3 and g.contacts()==3 and not r.m.lines[5]&2):
            return
        self.key_sequence=None
        d.enabled=True
        if seq["duration"] and seq["peak"]>d.power:
            self.spike=(r.time+seq["duration"],d.power)
            d.power=seq["peak"]

    def advance(self,ms):
        r=self.r
        with (r.cores(False) if not self.variant and r.m.backend=="native" else nullcontext()):
            for _ in range(round(2*ms)):
                if self.tcp:
                    if "IO" in self.tcp.links:
                        self.tcp.links["IO"].busy=bool(self.key_sequence or self.spike)
                    self.tcp.poll(r)
                    if getattr(r,"pickup",None):
                        r.pickup.external={link.channel for link in self.tcp.links.values() if link.client and link.endpoint in ("CAT1","CAT2")}
                if self.pending and not r.m.key and r.board.live:
                    key,hold=self.pending[0]
                    # AUTO needs counter gates and band setup before the TUNE
                    # edge when the browser just changed the exciter frequency.
                    if key!=9 or r.time>=self.tune_ready:
                        self.pending.pop(0)
                        r.press(key,hold=hold)
                if self.key_sequence:self.sequence_drive(r)
                if self.spike and r.time>=self.spike[0]:
                    r.plant.drive.power=self.spike[1]
                    self.spike=None
                r.step()
                if not self.drive_seen and "Drive trip" in getattr(r.board,"trip",()):
                    self.drive_seen=True
                self.forward.append(r.plant.forward)
                if not self.variant and r.elapsed % (20*36000) == 0 and "fast_swr" in r.m.rf:
                    m,q=r.m,r.plant
                    # A capacitor-side transfer can briefly remove forward RF
                    # without ending the stock search. Retain the existing trace.
                    active=bool(m.c.get(m.rf["enable"])&255 and (m.c.get(m.rf["state"])&255)<9)
                    if active and q.forward:
                        if not self.stock_active:self.stock_trace.clear()
                        fast=m.c.get(m.rf["fast_swr"])&65535
                        mean=m.c.get(m.rf["antenna_swr"]+2)&65535
                        self.stock_trace.append([int(r.time),*q.lc,round(swr(q.z),3),fast/100 or None,mean/100 or None])
                    self.stock_active=active and bool(q.forward or self.stock_active)
                word=self.relay_outputs(r,self.job[1].endswith(".pk1"))
                if word!=self.relay_word:
                    changed=word^self.relay_word
                    self.click_count+=1
                    keys=(1<<42)|(1<<23)  # K_IN / K_OUT
                    if changed & keys:
                        kind="key" if changed & keys & word else "release"
                    elif changed>>26 or changed & 0xfc00:
                        routing=changed & ((-1<<26)|0xfc00)  # filter, input or antenna
                        kind="band" if word & routing else "band-release"
                    else:
                        kind="atu-a" if word & changed else "atu-b"
                    self.clicks.append((r.time,(word&changed).bit_count(),(self.relay_word&changed).bit_count(),kind))
                    self.relay_word=word
                if self.variant and self.variant!='mixed2':
                    pitch=r.m.c.get(0x6040+4*179)
                    if pitch!=self.pitch:
                        if self.pitch:self.tones.append((self.tone_start,r.time,self.pitch,.25))
                        self.pitch=pitch
                        self.tone_start=r.time
                elif not self.variant and not r.board.live:
                    r.buzzer.sample(r)
                    break
        if not r.board.live:
            self.close_tcp()
            self.running=False
            self.key_sequence=None
            r.setptt(0)
            r.plant.drive.enabled=False

    _bench_fields = ('sweeps','cables','drive_seen','forward','relay_word','clicks',
                     'click_count','sp_request','tones','pitch','tone_start','backup')

    def checkpoint(self,d):
        import hashlib, tempfile, rig_state
        r=self.r
        if self.variant or hasattr(r,'replacement'):
            raise ValueError("Use EEPROM export for AUTO and mixed pairs")
        if r.ptt or r.plant.drive.enabled or self.key_sequence or self.pending or r.m.key:
            raise ValueError("Release RF, PTT and panel keys first")
        profile=self.job[1]
        key=json.dumps([profile,rig_state.identity(r.images)]).encode()
        folder=Path(os.environ.get("SPE_STATE_DIR",Path.home()/".spe-startup-lab"/"states"))
        path=folder/(hashlib.sha256(key).hexdigest()+".sperig")
        if d['op']=='saveState':
            if not r.board.live:raise ValueError("Press ON before saving")
            controls=dict(version=1,profile=profile,ui=d.get('ui',{}),
                          bench={k:getattr(self,k) for k in self._bench_fields})
            data=rig_state.capture(r,controls)
            folder.mkdir(mode=0o700,parents=True,exist_ok=True)
            with tempfile.NamedTemporaryFile(dir=folder,delete=False) as f:
                tmp=Path(f.name)
            try:
                tmp.write_bytes(data)
                tmp.replace(path)
            finally:
                tmp.unlink(missing_ok=True)
            self.t0=time.monotonic()
            return dict(ms=int(r.time))
        if not path.is_file():raise ValueError("No local state saved for this board and firmware pair")
        restored,c=rig_state.load(r.images,path)
        if (c.get('version')!=1 or c.get('profile')!=profile or
            restored.ptt or restored.plant.drive.enabled or not restored.board.live):
            raise ValueError("Incompatible web state")
        bench={k:c['bench'][k] for k in self._bench_fields}
        self.stock_trace.clear()
        self.stock_active=False
        self.r=restored
        vars(self).update(bench)
        self.region=restored.board.pa_version
        self.spike=self.key_sequence=None
        self.generation+=1
        self.running=False
        self.t0=time.monotonic()
        return dict(state=self.snapshot(),ui=c['ui'])

    def command(self,d):
        r=self.r
        op=d.get('op')
        if op=='unload':
            self.close_tcp()
            self.interrupted=None
            self.slots.clear()
            self.active.clear()
            self.backup=None
            self.r=self.job=None
            self.sweeps={}
            self.running=False
            return {}
        if op=='experimental':
            previous=self.slots
            version=BUNDLED
            self.slots={1:guest(1,'1graphic',version=version),2:guest(2,'2auto',version=version)}
            try:
                return self.manager(dict(op='program',profile=d['profile'],off=True,pickup=d.get('pickup',False)))['state']
            except Exception:
                self.slots=previous
                raise
        if op in ('stage','program','discard','slots','cycle','recover'):
            return self.manager(d)
        if r is None:
            if op=="release":return {}  # pagehide can unload before visibilitychange
            raise ValueError("Load a package first")
        if op=="tcp":
            if type(d.get("enabled")) is not bool:raise ValueError("Expected a TCP switch")
            if not d["enabled"]:
                self.close_tcp()
            elif not self.tcp:
                if not r.board.live or hasattr(r,"replacement"):
                    raise ValueError("Power on a stock or AUTO pair first")
                try:
                    self.tcp=SerialBridges(endpoints(d.get('rear') is True,d.get('remote') is True),inject=self.tcp_input,lines=not self.variant)
                except OSError as exc:
                    raise ValueError(str(exc)) from exc
            return self.snapshot()
        if self.tcp and "IO" in self.tcp.links:
            cable=self.tcp.links["IO"]
            if op in ("release","stopRF") or (op=="run" and not d.get("value")):
                cable.release()
            elif (cable.owns or cable.remote) and op in ("signal","pins"):
                raise ValueError("Release the external generator first")
        if op in ("saveState","loadState"):
            if self.tcp:raise ValueError("Disable TCP before saving or restoring a state")
            return self.checkpoint(d)
        if not r.board.live and op in ("run","advance","step","key","signal","reset","serial","railtest"):
            raise ValueError("Press ON first")
        if hasattr(r,'replacement'):
            if op in ('fault','supply') or (op=='serial' and d['port']=='USB') or (op=='key' and d['key'] in (9,13)) or (op=='signal' and d['enabled']):
                raise ValueError('Mixed SPI mode is receive-only. RF, TUNE, OP, USB injection and faults are unavailable.')
        if op=='bridge':
            if self.variant or r.ptt or r.plant.drive.enabled or type(d.get("trim")) is not bool:
                raise ValueError("Release RF and PTT on a stock pair before changing detector scale")
            mode=d.get("response","ideal")
            if mode!="ideal" and not d["trim"]:
                raise ValueError("Detector dynamics require meter compensation")
            r.plant.rf_response(mode)
            r.plant.bridge_trim=d["trim"]
            self.stock_trace.clear()
            self.stock_active=False
            return self.snapshot()
        if op=='thermal':
            if hasattr(r,'replacement') or r.ptt or r.plant.drive.enabled or self.key_sequence:
                raise ValueError('Use a stock or AUTO pair and release PTT and RF first')
            variable=d.get('variable',r.plant.variable_pa)
            ramp=d.get('ramp',r.plant.ramp_drive)
            if type(ramp) is not bool or (ramp and not isinstance(r,AutoRig)):
                raise ValueError("Drive ramp needs an AUTO pair")
            if type(variable) is not bool:raise ValueError("Invalid PA model")
            r.plant.environment(d['two'],number(d['ambient'],0,60),number(d['airflow'],0,2))
            r.plant.variable_pa=variable
            r.plant.ramp_drive=ramp
            return self.snapshot()
        pickup=getattr(r,'pickup',None)
        if op in ("pickup","stopRF"):
            if not pickup:raise ValueError("Load AUTO with RF pickup first")
            if op=="pickup":
                settings=pickup.settings.copy()
                for k,limit in (("delay",1000),("decay",1000),("residual",400)):
                    settings[k]=number(d.get(k,settings[k]),0,limit)
                for k in ("an4","counter","ignore","peak","disconnected","shared_loss"):
                    if type(d.get(k,settings[k])) is not bool:raise ValueError("Expected a pickup switch")
                    settings[k]=d.get(k,settings[k])
                if pickup.start is not None and pickup.started and any(
                        settings[k]!=pickup.settings[k] for k in ("delay","decay","residual","ignore")):
                    raise ValueError("Stop the RF tail before changing exciter response")
                pickup.settings=settings
                return self.snapshot()
        if op=='region':
            choices=PA_GAINS[int(self.job[1][-1])]
            if r.board.live or d.get('region') not in choices or len(choices)==1:
                raise ValueError("Select a supported PA version while powered off")
            self.region=r.board.pa_version=d['region']
            r.board.gain_db=choices[self.region]
            return self.snapshot()
        if op=='restart':
            self.boot(self.job,bytes(r.m.ee),self.variant,keep_loads=True)
        elif op=='railtest':
            if not hasattr(r,'replacement'):raise ValueError('Stage a mixed pair first')
            from mixed_supply import SupplyProbe,Mode
            choice=d['level']
            if choice not in ('off','low','mid','max','alarm'):raise ValueError('Unknown rail test')
            if not r.probe:r.probe=SupplyProbe(self.job[1])
            probe=r.probe
            probe.alarm=choice=='alarm'
            level={'low':0,'mid':1,'max':2}.get(choice,0)
            probe.request=Mode(0,1,level,int(choice not in ('off','alarm')),0,2,2,24,0,0)
        elif op=='monitor':
            if not hasattr(r,'replacement'):raise ValueError('Stage a mixed pair first')
            if d.get('line') not in ('link','tach') or type(d.get('on')) is not bool:
                raise ValueError('Invalid monitor input')
            if d['line']=='link':r.link=d['on']
            elif r.replacement==2:r.fan_mask=15 if d['on'] else 0
            else:raise ValueError('Tach control requires AUTO radio')
        elif op=='reset':
            if r.ptt or r.plant.drive.enabled or (pickup and pickup.started):raise ValueError('Release RF and PTT first')
            self.pending.clear()
            r.reset_cpu(int(number(d['side'],1,2))-1)
        elif op=='advance':
            self.running=False
            self.advance(int(number(d['ms'],1,250)))
        elif op=='pins':
            levels=d['lines']
            if len(levels)!=6 or any(type(v)!=bool for v in levels):raise ValueError('Invalid line levels')
            if self.variant:
                if any(levels[2:]):raise ValueError('AUTO has no virtual remote wake circuit')
                r.io.level[:6]=levels
                self.cables[:2]=levels[:2]
            else:
                self.cables=levels.copy()
                for i,v in enumerate(levels):r.io.set(i,v)
                r.board.schematic=True
            r.setptt(int(number(d['ptt'],0,3)))
        elif op=='read_panel':
            if not isinstance(r,AutoRig) or not all(r.io.level[:2]):
                raise ValueError('Connect AUTO USB first')
            if self.sp_request is None or r.time-self.sp_request[0]>=200:
                self.sp_request=(r.time,len(r.m.tx[1]))
                r.g.key(0xa0)
        elif op=='serial':
            if d["port"] not in CHANNELS:raise ValueError("Invalid UART")
            if self.tcp and "REMOTE" in self.tcp.links and d["port"]=="USB":raise ValueError("UART2 assigned to PORT remote")
            if d["port"]=="REMOTE" and not (self.tcp and "REMOTE" in self.tcp.links):raise ValueError("Select PORT remote first")
            ch,peer=CHANNELS[d["port"]],d["port"] in ("CAT1","CAT2")
            data=bytes.fromhex(d['hex'])
            if not 1<=len(data)<=128:raise ValueError('Send 1 to 128 bytes')
            if d["port"]=="USB" and not r.io.online:raise ValueError('USB disconnected')
            chip=r.p if peer else r.m
            if len(chip.rx[ch])+len(data)>512:raise ValueError('UART input queue full')
            if getattr(r,'replacement',0)==1:
                chip.rx[ch].extend(data)
                chip.flag(0x81040 if ch else 0x81030,512 if ch else 1<<27)
            elif self.variant:chip.rx[ch].extend(data)
            else:r.send(data,ch,peer,remote=d["port"]=="REMOTE")
        elif op=='supply':
            if self.variant:raise ValueError('AUTO uses its own supply fixture')
            if r.ptt or r.plant.drive.enabled or (pickup and pickup.started):raise ValueError('Release RF and PTT first')
            from pa_supply import configure,Settings,profiles
            info=profiles()[r.m.spec['sha']]
            volts=(36.,44.1,50.3) if self.job[1].endswith('.pk2') else info['volts']
            configure(r.board,Settings(volts,info['codes'],fall=500) if d['on'] else None)
        elif op=='fault':
            if d['name'] not in FAULTS or self.variant and d['name']=='RD9 low':
                raise ValueError('Fault unavailable')
            (r.board.faults.add if d['on'] else r.board.faults.discard)(d['name'])
        elif op in ('backup','dump','diff','restore','import'):
            self.running=False
            if r.ptt or r.plant.drive.enabled or (pickup and pickup.started):raise ValueError('Release RF and PTT first')
            buf=bytes(r.m.ee)
            if op=='backup':self.backup=buf
            if op=='dump':return dict(data=base64.b64encode(buf).decode(),profile=self.job[1],auto=bool(self.variant),mixed=getattr(r,'replacement',0))
            if op=='import':
                raw=base64.b64decode(d['data'],validate=True)
                if len(raw)!=len(buf) or d['profile']!=self.job[1] or d['auto']!=bool(self.variant) or d.get('mixed',0)!=getattr(r,'replacement',0):
                    raise ValueError('EEPROM size, type or profile mismatch')
                self.backup=raw
            if self.backup is None:raise ValueError('Take or import a snapshot first')
            if op=='restore':
                self.boot(self.job,self.backup,self.variant,keep_loads=bool(pickup))
            else:
                delta=[(i,a,b) for i,(a,b) in enumerate(zip(self.backup,buf)) if a!=b]
                return dict(count=len(delta),first=delta[:128],size=len(buf),state=self.snapshot())
        elif op=='run':
            self.running=bool(d['value'])
            self.t0=time.monotonic()
        elif op=='step':
            self.running=False
            self.advance(10)
        elif op=='key':
            k=int(number(d['key'],1,17))
            if k not in r.keys or len(self.pending)>=6:
                raise ValueError("Key unavailable or input queue full")
            self.pending.append((k,int(number(d['hold'],80,5000)) if d.get('hold') else None))
        elif op=='signal':
            if pickup and pickup.started:raise ValueError("Stop the exciter first")
            q=r.plant
            f=number(d['khz'],1000,60000)
            power=number(d['watts'],0,400)
            delay=number(d.get('alcDelay',0),0,1000)
            peak=number(d.get('peakW',0),0,400)
            duration=number(d.get('peakMs',0),0,1000)
            inp=int(number(d['port'],1,2))
            ant=int(number(d['ant'],1,6))
            if d.get('sweep'):
                if ant not in self.sweeps:raise ValueError("Load an S1P file for this antenna first")
                load=self.sweeps[ant]
                load.impedance(f)  # Reject gaps before enabling RF or PTT.
            else:
                load=Load(number(d['r'],0.1,5000),number(d['x'],-5000,5000))
            if pickup:pickup.prepare(r)
            q.loads.profiles[ant]=load
            q.loads.last=None
            if isinstance(r,AutoRig) and q.drive.khz!=f:
                self.tune_ready=r.time+150
            q.drive.port,q.drive.power,q.drive.khz=inp,power,f
            r.board.front.configure(bool(d.get("alc",False)),delay)
            q.drive.enabled=bool(d['enabled'])
            self.spike=None
            self.drive_seen=False
            self.key_sequence=None
            if isinstance(r,AutoRig) and d.get("sequence") and d["ptt"] and q.drive.enabled:
                q.drive.enabled=False
                r.setptt(0)
                self.key_sequence=dict(since=r.time,deadline=r.time+3000,peak=peak,duration=duration)
                return self.snapshot()
            if duration and peak>power and q.drive.enabled and d['ptt']:
                self.spike=(r.time+duration,power)
                q.drive.power=peak
            r.setptt(inp if d['ptt'] else 0)
        elif op in ('release','stopRF'):
            if isinstance(r,AutoRig):self.pending=[pair for pair in self.pending if pair[0]!=9]
            self.key_sequence=None
            r.board.front.ramp_w=0.
            if self.spike:
                r.plant.drive.power=self.spike[1]
                self.spike=None
            r.setptt(0)
            r.plant.drive.enabled=False
            if op=='stopRF':pickup.cut()
        elif op=='sweep':
            ant=int(number(d['ant'],1,6))
            example=d.get("example")
            if example is None:
                self.sweeps[ant]=Sweep.from_text(d["data"])
            elif example in ("EFHW","TR0003"):
                self.sweeps[ant]=Sweep(ROOT/"web"/"sweeps"/(example+".s1p"))
            else:
                raise ValueError("Unknown antenna example")
        elif op!='poll':
            raise ValueError("Unknown control")
        return self.snapshot()

    def snapshot(self):
        r=self.r
        if not r:return {}
        now=time.monotonic()
        if self.running:
            # Retain sub-ms remainder across polls. Bound catch-up after a
            # stalled browser without increasing the 500 us device quantum.
            elapsed=max(0,(now-self.t0)*1000)
            self.advance(min(85 if self.variant else 120,int(elapsed)))
            self.t0=now-(elapsed-int(elapsed))/1000
        m,q=r.m,r.plant
        bits=base64.b64encode(image_snapshot(r,bool(self.variant and self.variant.endswith('graphic.elf')))).decode()
        family=int(self.job[1][-1])
        tones=self.tones if self.variant and self.variant!='mixed2' else r.buzzer.history
        sp=None
        if self.sp_request and all(r.io.level[:2]):
            from binascii import crc_hqx
            tail=bytes(r.m.tx[1][max(self.sp_request[1],len(r.m.tx[1])-256):])
            i=tail.rfind(b'SP\x01\x01\x31\x00')
            frame=tail[i:i+69]
            if i>=0 and len(frame)==69 and crc_hqx(frame[:-2],65535)==int.from_bytes(frame[-2:],'little'):
                sp=base64.b64encode(frame).decode()
        protection=None
        if isinstance(r,AutoRig):
            from unified import Unified
            protection=Unified.protection_history(r.g)
        tcp={name:bool(link.client) for name,link in self.tcp.links.items()} if self.tcp else None
        return dict(rear=signals(r),tcp=tcp,pickup=r.pickup.status(r) if getattr(r,"pickup",None) else None,thermal=dict(auto=isinstance(r,AutoRig),ramp=q.ramp_drive,variable=q.variable_pa,ambient=q.ambient,airflow=q.airflow,
                    junction=None if q.junction is None else round(q.junction,1)),
                    protection=protection,peak=max(self.forward,default=0),mean=sum(self.forward)/max(len(self.forward),1),
                    stockSWR=None if self.variant else dict(response=q.response_mode,trim=getattr(q,"bridge_trim",False),
                        active=self.stock_active,points=list(self.stock_trace)),
                    sp=sp,tuning=r.trace if isinstance(r,AutoRig) else None,
                    audio=dict(board=self.generation,clickCount=self.click_count,clicks=list(self.clicks),count=len(tones),events=tones[-16:]),
                    wiring=None if self.variant else r.board.profile['model'],
                    name=self.job[1],family=family,ms=int(r.time),running=self.running,
                    pepADC=m.adc[8],clipped=r.board.front.clipped,inputW=r.board.front.actual,alcV=r.board.front.radio.volts,
                    ceiling=r.board.front.ceiling,driveSeen=self.drive_seen,paVersions=PA_GAINS[family],paVersion=r.board.pa_version,
                    backlight=min(16,m.ee[0x7FFF]) if self.variant in (None,"mixed2") else None,
                    live=r.board.live,lcd=bits,operating=web_state.snapshot(r),led=m.led if self.variant or m.writes else 255,
                    bench=instrumentation(r),auto=bool(self.variant),
                    active=[self.active[i].name+(" @"+self.active[i].version if self.active[i].version!="current" else "") for i in (1,2)],
                    lines=m.screen(),ptt=r.ptt,sequencing=bool(self.key_sequence),enabled=q.drive.enabled,route=q.loads.route,
                    valid=q.loads.valid,watts=round(q.forward,2),temp=round(q.temp,1),
                    swr=round(swr(q.z),2) if q.forward and q.z.real>0 else None,
                    antennaSwr=round(swr(q.load),2) if q.loads.valid and q.load.real>0 and
                               (q.forward or (isinstance(r,AutoRig) and r.tracking)) else None,
                    state=q.state,network=m.i2c.decode(),words=r.n,
                    writes=m.eeops['w'],pending=len(self.pending),adc=m.adc[:5],
                    filter=m.i2c.word(33)>>10 if family==1 else m.i2c.word(34))


def local_packages(folder):
    if not folder:return {}
    base=Path(folder).expanduser().resolve()
    allowed={x["name"] for x in stock_catalog()}
    found={}
    for path in base.rglob("*"):
        if path.name not in allowed or not path.is_file() or not path.resolve().is_relative_to(base):continue
        if path.stat().st_size>1048576:continue
        match=profile(path.read_bytes(),path.name)
        if match and match["name"]==path.name:found[path.name]=path
    return dict(sorted(found.items(),key=lambda item:item[0][-1]))


def discover_packages(folder, origin, config):
    """Private local additions supplement the bundled files on loopback only."""
    if folder is not None or origin:
        return local_packages(folder)
    packages = local_packages(ROOT / "firmware")
    if config.is_file():
        try:
            location = config.read_text(encoding="utf-8-sig").strip()
        except (OSError, UnicodeError):
            return packages
        for name, path in local_packages(location).items():
            packages.setdefault(name, path)
    return dict(sorted(packages.items(), key=lambda item:item[0][-1]))


class Server(ThreadingHTTPServer):
    def __init__(self,port=0):
        super().__init__(("127.0.0.1",port),Handler)
        self.origin=f"http://127.0.0.1:{self.server_port}"
        self.token=secrets.token_urlsafe(32)
        self.labs={}
        self.packages={}
        self.limit=4
        self.isolate=False
        self.guard=threading.Lock()

    def server_close(self):
        super().server_close()
        for lab in list(self.labs.values()):
            if isinstance(lab,Worker):lab.close()
            else:
                with lab.lock: lab.close_tcp()

    def service_actions(self):
        with self.guard:
            for key,lab in list(self.labs.items()):
                age=time.monotonic()-lab.touched
                if lab.lock.acquire(False):
                    try:
                        if isinstance(lab,Worker):
                            if age>900 or lab.empty or not lab.process.is_alive():
                                lab.close()
                                del self.labs[key]
                            continue
                        if age>10:lab.close_tcp()
                        if (lab.r is None and not lab.slots and not lab.interrupted and age>1) or age>900:
                            del self.labs[key]
                        elif lab.r is not None and age>3 and (lab.r.ptt or lab.r.plant.drive.enabled or lab.key_sequence or getattr(getattr(lab.r,"pickup",None),"started",False)):
                            lab.key_sequence=None
                            lab.r.setptt(0)
                            lab.r.plant.drive.enabled=False
                            if getattr(lab.r,"pickup",None):lab.r.pickup.stop()
                    finally:
                        lab.lock.release()


class Handler(BaseHTTPRequestHandler):
    def reply(self,code,body,mime='application/json'):
        if not isinstance(body,bytes):body=json.dumps(body,allow_nan=False).encode()
        self.send_response(code)
        self.send_header("Content-Type",mime if mime=="audio/wav" else mime+"; charset=utf-8")
        self.send_header("Content-Length",str(len(body)))
        self.send_header("Cache-Control","no-store")
        self.send_header("Content-Security-Policy","default-src 'self'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'")
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self,*args):pass

    def do_GET(self):
        if self.path not in ASSETS:return self.reply(404,{})
        file,mime=ASSETS[self.path]
        self.reply(200,(ROOT/'web'/file).read_bytes(),mime)

    def do_POST(self):
        server=self.server
        if self.path not in ('/api','/upload'):return self.reply(404,{})
        if self.headers.get('Origin')!=server.origin or not secrets.compare_digest(
            self.headers.get('Authorization','').encode(),('Bearer '+server.token).encode()):
            return self.reply(403,dict(error="Open the full link from the Startup Lab console."))
        try:
            size=int(self.headers.get('Content-Length',0))
            if not 0<size<=1048576:raise ValueError("Expected 1 byte to 1 MiB")
            self.connection.settimeout(10)
            raw=self.rfile.read(size)
            key=self.headers.get('X-Lab','')
            if len(key)!=36:raise ValueError("Missing lab session")
            d=dict(target=self.headers.get('X-Target',''),off=self.headers.get('X-Power')=='off')
            if self.path=='/api':
                d=json.loads(raw)
                if not isinstance(d,dict):raise ValueError("Expected control object")
                if server.isolate and d.get("op")=="tcp":raise ValueError("TCP requires the local web server")
                if server.isolate and d.get("op") in ("loadState","saveState"):
                    raise ValueError("State files require a local non-isolated session")
                if d.get("op")=="catalog":
                    return self.reply(200,dict(localStates=not server.isolate,experimental=BUNDLED,pickup=pickup_available(),packages=list(server.packages),versions=versions(),models=MODELS,stockOnly=[x['name'] for x in stock_catalog() if x.get('stock_only')],builds=[x['name'] for x in catalog()]))
            local=self.path=="/api" and d.get("op")=="local"
            if local:
                path=server.packages.get(d.get("name"))
                if not path or path.stat().st_size>1048576:raise ValueError("Local package unavailable")
                raw=path.read_bytes()
                match=profile(raw,path.name)
                if not match or match["name"]!=path.name:raise ValueError("Local package changed")
            with server.guard:
                now=time.monotonic()
                if key not in server.labs:
                    if not local and self.path!='/upload' and d.get('op') not in ('stage','slots','experimental'):return self.reply(409,dict(error="Session ended. Reload your package."))
                    if len(server.labs)>=server.limit:return self.reply(503,dict(error="All labs are in use."))
                    server.labs[key]=Worker() if server.isolate else Lab()
                lab=server.labs[key]
                lab.touched=now
            with lab.lock:
                if local:
                    result=lab.handle(d,raw,0,path.name)
                else:
                    result=lab.handle(d,raw if self.path=='/upload' else None,
                                      int(self.headers.get('X-CPU','0')),self.headers.get('X-Image',''))
            self.reply(200,result)
        except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError):pass
        except (ValueError,TypeError,KeyError,IndexError,OverflowError,ArithmeticError,StopIteration) as e:
            self.reply(400,dict(error=str(e)[:140]))
        except Exception:
            import traceback
            traceback.print_exc()
            if 'lab' in locals():lab.running=False
            self.reply(500,dict(error="Simulation stopped. See the server console."))


def main():
    os.environ.setdefault("SPE_LCD_MODULE","LT-24064A1-603")
    p=argparse.ArgumentParser()
    p.add_argument('--port',type=int)
    p.add_argument('--origin',help='Trusted HTTPS origin of a private reverse proxy')
    p.add_argument('--library',help='Local directory of catalogued packages')
    p.add_argument('--isolate',action='store_true')
    p.add_argument('--no-open',action='store_true')
    args=p.parse_args()
    if "SPE_FAST" not in os.environ:
        from fast_blocks import library
        try:
            library()
        except (RuntimeError,OSError):
            print("Using Python simulator. See README for native acceleration.")
        else:
            os.environ["SPE_FAST"]="native"
    try:
        server=Server(8765 if args.port is None else args.port)
    except OSError as exc:
        import errno
        if args.port is not None or args.origin or exc.errno not in (errno.EADDRINUSE,10048):raise
        print("Port 8765 in use. Opening a separate local session.")
        server=Server(0)
    config=Path.home()/".spe-startup-lab"/"library.txt"
    server.packages=discover_packages(args.library, args.origin, config)
    server.isolate=bool(args.isolate or args.origin)
    if args.origin:
        parsed=urlsplit(args.origin)
        if parsed.scheme!='https' or not parsed.hostname or args.origin!='https://'+parsed.netloc:
            p.error('Use an HTTPS origin without a path')
        server.origin=args.origin
    url=server.origin+'/#'+server.token
    print('Private Startup Lab link (keep private): '+url,flush=True)
    if not args.no_open and not args.origin:webbrowser.open(url)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()


if __name__=='__main__':main()

"""Optional offline PA supply. No physical interface. Times are simulated ticks."""
from dataclasses import dataclass
from pathlib import Path
import json, math, csv
from functools import lru_cache
import rsp
from supply_logic import signals
from wiring import selector_2011
from board_profiles import FAMILIES

@lru_cache(maxsize=1)
def profiles():
    root=Path(__file__).resolve().parent.parent / "evidence"
    def rows(name):
        with (root/name).open(encoding="utf-8-sig") as f:
            return {r['file']:r for r in map(json.loads,f)}
    maps=rows("guard-map.jsonl")
    cal=rows("guard-cal.jsonl")
    out={}
    with (root/'rails-builds.csv').open(encoding='utf-8-sig') as f:
        for x in csv.DictReader(f):
            n=x['file']
            m=maps[n]
            d=cal[n]['rows'][0]
            two=n.endswith('pk1')
            knots=() if two else tuple(int(a) for a in x['P1_LMH'].split('/'))
            sha=m['main_sha256']
            files=out.get(sha,{}).get('files',())+(n,)
            label=n if len(files)==1 else 'June V3 1.3K / 1.5K'
            out[sha]=dict(file=label,files=files,two=two,taurus=n.endswith('pk4'),codes=knots,
                volts=(30.,35.,48.) if two else (32.,38.,48.),
                gain=d['mul_ram']/100,tx=m['tx'],op=m['operate'],temperature=m['temp'])
    for sha,row in json.loads((root/'extra-profiles.json').read_text()).items():
        data=row['supply']
        for key in ('files','codes','volts'):data[key]=tuple(data[key])
        out[sha]=data
    for row in out.values():
        for base in ("30_09_20_D","02_12_20_C"):
            if base+".pk2" in row["files"] and base+".pk3" not in row["files"]:
                row["files"]+=(base+".pk3",)
    return out

def current_code(info, amps, scale=1.0):
    """Unclipped count. The two Taurus families share a midpoint sensor."""
    board = FAMILIES[int(info["files"][0][-1])]
    return board.current_zero + round(amps * 10 * scale / info["gain"] / board.current_step)


def sample10(code):
    return max(0, min(1023, code))


@dataclass(frozen=True)
class Settings:
    volts: tuple
    codes: tuple
    rise: float=60
    fall: float=300
    resistance: float=.05
    bias: float=.5
    load: float=0
    sensor: float=1
    voltage_sensor: float=1
    require_rf_sample: bool=False
    reference_2011: bool=False
    module: str=""
    continuous_limit: bool=False
    sensor_ms: float=0.0  # Optional first-order response, not a measured constant.
    def __post_init__(self):
        if self.module and self.module not in rsp.MODULES:raise ValueError("Unknown PA module")
        if self.continuous_limit and self.module!="RSP-3000-48":raise ValueError("Continuous mode needs RSP-3000-48")
        if len(self.volts)!=3 or not 0<self.volts[0]<=self.volts[1]<=self.volts[2]<=79:
            raise ValueError('Specify three ordered simulation voltages above 0 and up to 79 V')
        if self.codes and (len(self.codes)!=3 or not 0<=self.codes[0]<self.codes[1]<self.codes[2]<=255 or
                           any(int(k)!=k for k in self.codes)):
            raise ValueError('P1 knots must be three increasing bytes')
        for key,lo,hi in [('sensor_ms',0,10000),('rise',0,10000),('fall',0,10000),('resistance',0,10),('bias',0,100),
                          ('load',0,100),('sensor',.01,10),('voltage_sensor',.01,10)]:
            if not lo<=getattr(self,key)<=hi:raise ValueError(f'{key} must be within {lo} to {hi}')

class Supply:
    # Defaults for rigs saved before the optional module model.
    dc_ok = limited = False
    bias_block = "Waiting"
    def __init__(self,board,settings):
        self.info=profiles()[board.r.m.spec['sha']]
        if self.info['two']==bool(settings.codes):raise ValueError('Use relay selection on 2K only')
        self.cfg=settings
        rsp.reset(self)
        self.bias_block='Waiting'
        self.saved=board.r.p.adc[1:3]
        self.measured_a=self.measured_v=0.
        self.rail=self.target=self.current=self.out=0.
        self.command='Waiting'
        self.saturated=False
        self.enabled=False
        self.detectors=None
        self.threshold=0
        self.inputs=signals(board,self.info["two"])
        from bias_path import bias_path
        self.gate = bias_path(False, False, 0)

    def observe_rf(self,drive,forward,threshold=0):
        self.detectors=(drive,forward)
        self.threshold=threshold


    def select(self,r):
        volts=self.cfg.volts
        if self.info['two']:
            sel=r.p.lines.get(6,0)&3
            self.command=f'RG1:0 {sel:02b}'
            if self.cfg.reference_2011:
                return volts[selector_2011(sel)[0]]
            if sel==2:
                self.command+=' unknown, hold'
                return self.target
            return volts[{3:0,1:1,0:2}[sel]]
        code=r.m.pots[1]
        self.command=f'P1 {code}'
        if code is None:return 0.
        a,b,c=self.cfg.codes
        x,y,z=volts
        if code<=a:return x
        if code>=c:return z
        if code<b:return x+(y-x)*(code-a)/(b-a)
        return y+(z-y)*(code-b)/(c-b)

    def step(self,b):
        r=b.r
        self.inputs=signals(b,self.info['two'],self.detectors,self.threshold)
        self.detectors=None
        if self.cfg.module:
            rsp.advance(self,b,r.delta/36000,rsp.MODULES[self.cfg.module])
        else:
            self.generic_step(b,r)
        if self.rail<.001:self.rail=0.
        self.draw(b,0)

    def generic_step(self,b,r):
        valid=self.inputs.rail_requested
        self.enabled=b.pa and b.live and not b.alarm and valid
        self.target=self.select(r) if self.enabled else 0.
        if not self.enabled:self.command="RF0 / PA off"
        tau=self.cfg.rise if self.target>self.rail else self.cfg.fall
        self.rail+=(self.target-self.rail)*(-math.expm1(-r.delta/36000/tau) if tau else 1)


    def draw(self,b,watts):
        from bias_path import bias_path
        self.gate = bias_path(self.inputs.bias_requested,
                              getattr(b, "analog", False) and b.comparators.inhibit,
                              self.rail)
        if getattr(b,"analog",False) and b.comparators.inhibit:self.bias_block="Comparator"
        elif b.trip:self.bias_block="Protection pin"
        elif not self.inputs.bias_requested:self.bias_block="RF1"
        elif not self.enabled or not self.rail:self.bias_block="Rail"
        elif self.cfg.require_rf_sample and self.inputs.rf_quiet is None:self.bias_block="Missing RF sample"
        else:self.bias_block=""
        biased=not self.bias_block
        fixed=(self.cfg.bias+self.cfg.load) if biased else 0.
        demand=watts if biased and not b.trip else 0.
        R=self.cfg.resistance
        # Stable branch of V = Voc - R I and I = Ifixed + P/(eff V).
        limit=min(b.limit,self.rail/R if R else b.limit)
        spec=rsp.MODULES.get(self.cfg.module)
        if spec and spec.amps<=limit:
            limit=spec.amps
            self.limited=fixed>limit or demand>max(0,limit-fixed)*max(0,self.rail-limit*R)*b.eff
        fixed=min(fixed,limit)
        cap=min(limit,(self.rail/R+fixed)/2) if R else limit
        self.out=min(demand,(cap-fixed)*max(0,self.rail-cap*R)*b.eff)
        head=self.rail-R*fixed
        disc=max(0,head*head-4*R*self.out/b.eff)
        extra=2*self.out/b.eff/(head+math.sqrt(disc)) if self.out else 0.
        self.current=b.amps=min(limit,fixed+extra)
        b.vout=max(0.,self.rail-R*self.current)
        self.dc_ok=bool(self.enabled and self.target and .9*self.target<=b.vout<=1.1*self.target)
        b.alc=1-self.out/watts if watts else 0.
        return self.out

    def inject(self,b):
        # Use nominal calibration, never auto-cancel a changed virtual EEPROM trim.
        a,v = self.current,b.vout
        if self.cfg.sensor_ms:
            # Integrate once per simulated time step, even on repeated ADC reads.
            now = b.r.time
            last = getattr(self, "_sample_ms", now - b.r.delta/36000)
            dt = now - last
            if dt < 0:
                self.measured_a = self.measured_v = 0.
                dt = b.r.delta/36000
            self._sample_ms = now
            alpha = -math.expm1(-dt/self.cfg.sensor_ms)
            self.measured_a += (a-self.measured_a)*alpha
            self.measured_v += (v-self.measured_v)*alpha
            a,v = self.measured_a,self.measured_v
        i = current_code(self.info,a,self.cfg.sensor)
        v = round(v*10*self.cfg.voltage_sensor/.782)
        self.saturated = min(i,v)<0 or max(i,v)>1023
        b.r.p.adc[1:3]=[sample10(v),sample10(i)]


def configure(board,settings=None):
    old=board.pa_model
    if settings is None:
        if old:board.r.p.adc[1:3]=old.saved
        board.pa_model=None
    else:
        if board.supply:raise ValueError('Release legacy Supply ADCs first')
        model=Supply(board,settings)
        if old:model.saved,model.rail=old.saved,old.rail
        board.pa_model=model
    board.vout=board.amps=board.alc=0
    board.on_time=None
    board.record('PA simulation '+('on' if settings else 'off'))

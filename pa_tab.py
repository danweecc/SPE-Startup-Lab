"""PA supply simulation controls in RF & I/O."""
from panel import row,label,btn,field,TEAL,GOLD,SUB,BG
from pa_supply import Settings,profiles,configure

class PATab:
    def __init__(self,u,parent):
        self.u=u
        self.last=None
        self.name=label(row(parent,BG),'',TEAL,11)
        label(row(parent),'Synthetic PSU and current sensor   •   Examples only',GOLD)
        label(row(parent),'RF0 enables the rail. RF1 enables bias and the test load.',SUB)
        from tkinter import ttk
        from rsp import MODULES
        w=row(parent)
        label(w,'PA module',SUB)
        self.module=ttk.Combobox(w,values=('Generic',*MODULES,'RSP-3000-48 continuous'),state='readonly',width=25)
        self.module.pack(side='left')
        btn(w,'Fit LCD volts',self.fit_lcd)
        self.measured=btn(w,'1.3K RX',lambda:self.fit_lcd(True))
        self.edits={}
        self.labels={}
        for title,keys in [
            ('Supply V',('LOW','MID','MAX')),('P1 codes',('L','M','H')),
            ('Time constants (ticks)',('rise','fall')),('DC model',('ohms','bias A')),
            ('Test load',('extra A','sensor x'))]:
            w=row(parent)
            label(w,title).configure(width=19)
            for key in keys:
                self.labels[key]=label(w,key,SUB)
                self.edits[key]=field(w,'',5)
        w=row(parent)
        btn(w,'Example values',self.reset)
        btn(w,'Apply simulation',self.apply,'#156558')
        btn(w,'Release ADCs',lambda:configure(self.u.r.board))
        self.live=label(row(parent),'',TEAL,11,True)
        self.live.configure(height=6,justify='left')
        label(row(parent),'PA current limit and efficiency come from Power and faults.',SUB)
        label(row(parent),'Extra A draws current in TX without adding RF. It can trip protection.',SUB,9)
        label(row(parent),'This tab drives CPU2 AN1/2 even with Load & heat disabled.',SUB,9)
        self.draw()

    def reset(self):
        self.module.current(0)
        p=self.info
        for j,(e,v) in enumerate(zip(self.edits.values(),[*p['volts'],*(p['codes'] or ['-']*3),60,300,.05,.5,0,1])):
            e.config(state='normal')
            e.delete(0,'end')
            e.insert(0,str(v))
            if p['two'] and 3<=j<6:e.config(state='disabled')

    def fit_lcd(self,measured=False):
        from tkinter import simpledialog, messagebox
        from rail_feedback import reading, fit, is_13, RX_13
        board=self.u.r.board
        if self.last is not board:
            self.draw()
            return
        two_levels=self.info['file'].endswith('pk5')
        names="HALF FULL" if two_levels else "LOW MID MAX"
        if measured and not is_13(self.u.r,self.info):return
        values=' '.join(map(str,RX_13)) if measured else simpledialog.askstring("Fit simulated supply",
            f"Enter settled OPERATE RX V PA readings in order {names}, separated by spaces.\n"
            "Uses the running virtual unit's P1 codes and voltage gain.\n"
            "Only the simulation fields change. Check them before Apply.",
            parent=self.live)
        if values is None:return
        try:
            if board is not self.u.r.board:raise ValueError("Build changed")
            readings=tuple(map(float,values.split()))
            if len(readings)!=len(names.split()):raise ValueError('Enter one reading per level')
            volts,codes=fit(readings,reading(self.u.r.m,self.info))
        except ValueError as exc:
            messagebox.showerror("Cannot fit supply",str(exc),parent=self.live)
            return
        for e,v in zip(self.edits.values(),(*volts,*codes)):
            e.delete(0,'end')
            e.insert(0,str(v))

    def apply(self):
        r=self.u.r
        if self.last is not r.board:
            self.draw()
            raise ValueError('Review the newly loaded build before applying')
        v=[e.get() for e in self.edits.values()]
        choice=self.module.get()
        module='' if choice=='Generic' else choice.split()[0]
        configure(r.board,Settings(tuple(map(float,v[:3])),() if self.info['two'] else tuple(map(int,v[3:6])),*map(float,v[6:]),module=module,continuous_limit=choice.endswith('continuous')))

    def draw(self):
        r=self.u.r
        b=r.board
        if self.last is not b:
            self.info=profiles()[r.m.spec['sha']]
            self.last=b
            from rail_feedback import is_13
            self.measured.config(state='normal' if is_13(r,self.info) else 'disabled')
            pk5=self.info['file'].endswith('pk5')
            self.labels['LOW'].config(text='HALF' if pk5 else 'LOW')
            self.labels['MID'].config(text='FULL' if pk5 else 'MID')
            self.labels['MAX'].config(text='Upper knot' if pk5 else 'MAX')
            self.name.config(text=self.info['file']+'    /    '+('Relay selection' if self.info['two'] else 'P1 interpolation'))
            self.reset()
            if b.pa_model and b.pa_model.cfg.module:
                cfg=b.pa_model.cfg
                self.module.set(cfg.module+(' continuous' if cfg.continuous_limit else ''))
            if b.pa_model:
                c=b.pa_model.cfg
                for e,v in zip(self.edits.values(),(*c.volts,*(c.codes or ('-',)*3),c.rise,c.fall,c.resistance,c.bias,c.load,c.sensor)):
                    if v!='-':
                        e.delete(0,'end')
                        e.insert(0,str(v))
        q=b.pa_model
        feedback="CPU1 feedback pending"
        m=r.m
        if hasattr(m,'u'):
            from rail_feedback import reading
            data=reading(m,self.info)
            if data['computed'] is not None:
                feedback=f"CPU1 AN1 {data['adc']}   gain {data['gain']}   RAM V PA {data['actual']/10:.1f} V"
                if data['codes']:feedback+='   P1 '+'/'.join(map(str,data['codes']))
        if not q:
            self.live.config(text='Released   |   Manual or legacy ADC inputs\n'+feedback)
            return
        m=r.m
        self.live.config(text=(
            f"{q.cfg.module or 'Generic'}   DC OK {int(q.dc_ok)}   limit {int(q.limited)}   bias block {q.bias_block or '-'}\n"
            f"Bias request {int(q.gate.request)}    predicted gate command {int(q.gate.positive)}\n"
            f"{q.command}    target {q.target:.1f} V    rail {b.vout:.2f} V\n"
            f"PA {b.amps:.2f} A   AN1 {r.p.adc[1]}   AN2 {r.p.adc[2]}  "+('CLIPPED' if q.saturated else '')+'\n'
            f"RF0 {int(b.rc)}  RF1 {m.lines.get(5,0)>>1&1}  RA6 {m.lines.get(0,0)>>6&1}  ALC {m.lines.get(6,0)&3:02b}\n"
            f"{feedback}\n"
            f"TX {m.c.get(q.info['tx'])&255}    OPERATE {m.c.get(q.info['op'])&255}    P0 {m.pots[0]}   P1 {m.pots[1]}"))

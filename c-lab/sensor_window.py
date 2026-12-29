"""Nonblocking AUTO diagnostics. Read the UART only by observing new bytes."""
from collections import deque
from math import exp
from continuous import IO
from sensor_report import decode


class SensorView:
    def __init__(self):
        self.owner=None
        self.samples=deque(maxlen=2000)
        self.events=deque(maxlen=5)
        self.last=None
        self.pending=None
        self.note='Waiting for AUTO'
        self.prev=None
        self.tail=0
        self.next=0

    def sample(self,r,connected=False):
        if self.owner is not r.m:
            self.__init__()
            self.owner=r.m
        m=r.m
        gate=not (m.lines.get(3,0)&1) and (m.c.get(IO+0xc00)&0x807a)==0x800a
        count=m.c.get(IO+0xc10)
        moving=None if not gate or self.prev is None or count<self.prev else count>self.prev
        self.prev=count if gate else None
        v=m.adc[4]
        self.tail=max(v,self.tail*exp(-.5/220))
        self.samples.append((r.n/2,moving,count,v,self.tail))
        if connected:
            self.pending=None
            self.note='LAB connected · live pins only'
            return
        if self.pending is not None:
            start,pos=self.pending
            data=m.tx[1]
            idx=data.find(b'SP\x01\x21\x10\x00',pos)
            if idx>=0 and len(data)>=idx+36:
                try:
                    q=decode(bytes(data[idx:idx+36]))
                except ValueError:
                    self.note='CRC error'
                else:
                    if not self.last or any(q[k]!=self.last[k] for k in ('flags','counter_only','envelope_only','paired')):
                        self.events.append(f"{r.n/2000:7.3f} s    paired {q['paired']}    counter only {q['counter_only']}    envelope only {q['envelope_only']}")
                    self.last=q
                    self.note='Guest report' if q['fresh'] else 'Stale gate report'
                self.pending=None
            elif r.n-start>100:
                self.note='No reply · rebuild AUTO guest'
                self.pending=None
        if self.pending is None and r.n>=self.next:
            self.pending=(r.n,len(m.tx[1]))
            r.key(0xad)
            self.next=r.n+200


class SensorWindow:
    def __init__(self,root):
        import tkinter as tk
        from panel import BG,CARD,TEAL,INK,GOLD,SUB
        self.view=SensorView()
        self.win=w=tk.Toplevel(root,bg=BG,padx=16,pady=14)
        w.title('Startup Lab   /   RF input diagnostics')
        def line(text='',color=INK,size=11,**opts):
            l=tk.Label(w,text=text,bg=BG,fg=color,font=('Segoe UI',size),anchor='w',justify='left',**opts)
            l.pack(fill='x',pady=3)
            return l
        line('RF input   /   Last simulated second',TEAL,15)
        self.current=line()
        self.plot=tk.Canvas(w,width=670,height=164,bg=CARD,highlightthickness=0)
        self.plot.pack()
        line('Teal  AN4 counts      Gold  220 ms decay reference      Blue  counter moving      Gray  gate unavailable',SUB,9)
        self.report=line()
        self.alert=line('',GOLD)
        self.log=line('',SUB,10,height=5)
        line('Diagnostic evidence only. Zero counts cannot establish RF silence.',GOLD,10)

    def render(self):
        from panel import TEAL,GOLD,SUB
        v=self.view
        if not v.samples:return
        t,moving,count,level,_=v.samples[-1]
        state='gate unavailable' if moving is None else 'moving' if moving else 'stationary'
        self.current.config(text=f'{t/1000:.3f} s    TMR4 {count} · {state}    AN4 {level}    {v.note}')
        c=self.plot
        c.delete('all')
        scale=max(16,max(row[4] for row in v.samples))
        for y,text in [(12,str(round(scale))),(118,'0'),(144,'T4')]:
            c.create_text(25,y,text=text,fill=SUB)
            c.create_line(49,y,661,y,fill='#354753')
        lines=[[],[]]
        previous=False
        for ms,move,_,a,b in v.samples:
            x=661-(t-ms)*.61
            lines[0].extend((x,118-106*a/scale))
            lines[1].extend((x,118-106*b/scale))
            if move!=previous:
                if previous is not False:c.create_line(start,144,x,144,width=7,fill=SUB if previous is None else '#65adff')
                previous=move
                start=x

        if previous is not False:c.create_line(start,144,661,144,width=7,fill=SUB if previous is None else '#65adff')
        if len(lines[0])>=4:
            c.create_line(*lines[1],fill=GOLD,dash=(4,3))
            c.create_line(*lines[0],fill=TEAL,width=2)
        q=v.last
        self.report.config(text=(f"Last report at {q['ms']} ms    Episodes {q['episodes']}    Paired {q['paired']}    Counter only {q['counter_only']}    Envelope only {q['envelope_only']}" if q else 'Awaiting sensor report'))
        alerts=[s for k,s in ((1,'Recurring counter only'),(2,'Recurring envelope only'),(4,'IC1/count mismatch')) if q and q['flags']&k]
        self.alert.config(text='  /  '.join(alerts) or ('No recurring flags in last report' if q else 'Advisories unavailable'))
        self.log.config(text='\n'.join(reversed(v.events)))

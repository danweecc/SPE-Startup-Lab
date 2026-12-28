"""Three offline firmware paths in one Tk window, optional loopback LAB2."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import time
from autonomous import Pair,catalog
from unified import Unified,new_workspace,MODES
from bridge import Bridge
from build import build,image_file

class Session:
    def __init__(self,mode="AUTO",index=7,path=None):
        self.mode=mode
        self.temp=None
        self.ptt=0
        if mode=="Original":
            from timeline import fresh
            self.r=fresh(Path(path),{})
            self.name=Path(path).name
            return
        self.name=catalog()[index]["name"]
        if mode=="AUTO":
            if not all(image_file(str(j)+"auto").exists() for j in (1,2)):
                build(watch=True,autonomous=True)
            r=self.r=Pair(index)
            r.advance(320)
            r.board=SimpleNamespace(live=True)
            r.io=SimpleNamespace(online=True,set=lambda *args:None)
        else:
            if not image_file("1watch").exists():
                build(watch=True)
            self.temp=TemporaryDirectory()
            db=Path(self.temp.name)/"lab"
            new_workspace(db,index)
            r=self.r=Unified(db,False)
            r.frequency(7100)

    def close(self):
        if self.temp:
            self.temp.cleanup()
        if self.mode=="Original":
            self.r.buzzer.stop()

    def step(self):
        r=self.r
        if self.mode=="AUTO":
            # Voltage is an external stimulus. Select a nominal fixture
            # from the requested level. No guest memory is written.
            level=r.get(960)
            targets=((300,350,480),(360,441,503),(320,380,480))
            r.p.adc[1]=round(targets[min(2,r.family-1)][level-1]/0.782) if level else 0
        r.step()

    def key(self,k):
        if self.mode=="Original":
            self.r.press(k)
        else:
            self.r.send(bytes([85,85,85,1,k,k]))

    def inputs(self,ptt,khz,drive):
        r=self.r
        if self.mode=="Original":
            r.setptt(ptt)
        elif self.mode=="AUTO":
            r.p.port[5]=0 if ptt&1 else 4096
            r.p.port[3]=0 if ptt&2 else 16384
            r.frequency_khz=khz
            r.m.adc[4]=drive
        else:
            r.dual_ptt(ptt,1,2)
            r.frequency(khz)

    def status(self):
        r=self.r
        if self.mode=="Original":
            return f"Original   |   {r.time/1000:.2f} s"
        msg=f"{MODES[r.get(110)]}   |   {r.time/1000:.2f} s   |   CPU faults  {r.m.report()['fault']} / {r.p.report()['fault']}"
        if self.mode=="AUTO":
            msg+=f"   |   K_OUT {r.contacts()&1}    KIN {r.contacts()>>1}    RF1 {r.m.lines[5]>>1&1}    Inhibit {r.p.lines[1]>>14&3}"
        return msg


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--profile",type=int,choices=range(37),default=7)
    parser.add_argument("--port",type=int,default=17332)
    parser.add_argument("--headless",action="store_true")
    parser.add_argument("--seconds",type=float,default=0)
    args=parser.parse_args()
    session=Session(index=args.profile)
    if args.headless:
        bridge=Bridge(args.port)
        start=time.monotonic()
        print("AUTO LAB2 ready",session.name,flush=True)
        try:
            while not args.seconds or time.monotonic()-start<args.seconds:
                bridge.poll(session.r)
                session.step()
        finally:
            bridge.close()
            session.close()
        return
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox
    from panel import BG,CARD,TEAL,INK,GOLD,row,label,btn,pick
    root=tk.Tk()
    root.title("SPE Startup Lab   /   Firmware comparison")
    root.configure(bg=BG,padx=18,pady=14)
    bar=row(root)
    label(bar,"STARTUP LAB",TEAL,14)
    label(bar,"OFFLINE    /    Temporary EEPROM",GOLD)
    bar=row(root)
    mode=pick(bar,["AUTO","WATCH","Original"],12)
    profile=pick(bar,[x["name"] for x in catalog()],27)
    profile.current(args.profile)
    mode.current(0)
    bridge=None
    paused=False

    def load():
        nonlocal session,bridge,paused
        path=None
        if mode.get()=="Original":
            path=filedialog.askopenfilename(title="Select your original SPE firmware")
            if not path:return
        try:
            new=Session(mode.get(),profile.current(),path)
        except Exception as e:
            messagebox.showerror("Load failed",str(e))
            return
        if bridge:bridge.drop()
        session.close()
        session=new
        paused=False
        ptt.current(0)
        freq.set("7100")
        drive.set(0)

    btn(bar,"Load / reset",load)
    title=label(row(root),"",TEAL,12)
    lcd=tk.Label(root,bg="#cce8ce",fg="#102824",font=("Consolas",19,"bold"),
                 anchor="w",justify="left",width=41,height=8,padx=16,pady=14)
    lcd.pack(fill="x",pady=8)
    status=label(row(root),"",INK,10,True)

    def press(k):
        try:session.key(k)
        except ValueError as e:status.config(text=str(e))
    bar=row(root)
    for name,k in [("INPUT",1),("ANT",4),("DISPLAY",12),("OPERATE",13),("SET",17),("◀",15),("▶",16)]:
        btn(bar,name,lambda k=k:press(k))
    bar=row(root)
    label(bar,"PTT")
    ptt=pick(bar,["Off","Input 1","Input 2"],10)
    ptt.current(0)
    label(bar,"Counter kHz")
    freq=tk.StringVar(value="7100")
    ttk.Entry(bar,textvariable=freq,width=9).pack(side="left",padx=5)
    label(bar,"AN4 counts")
    drive=tk.IntVar()
    ttk.Spinbox(bar,from_=0,to=1023,textvariable=drive,width=6).pack(side="left")
    def apply():
        try:
            f,v=int(freq.get()),drive.get()
            if not 0<=f<=60000 or not 0<=v<=1023:raise ValueError("Out of range")
            session.inputs(ptt.current(),f,v)
        except (ValueError,tk.TclError) as e:messagebox.showerror("Input",str(e))
    btn(bar,"Apply",apply)
    label(row(root),"AN4 applies to AUTO only. The original target uses its own frequency source.",GOLD,9)
    def toggle():
        nonlocal paused
        paused=not paused
    def lab():
        nonlocal bridge
        if bridge:
            bridge.close()
            bridge=None
        else:
            try:bridge=Bridge(args.port)
            except OSError as e:messagebox.showerror("LAB",str(e))
    bar=row(root)
    btn(bar,"Pause / resume",toggle)
    btn(bar,"Toggle SPE-dash LAB",lab)
    def tick():
        nonlocal paused
        try:
            start=time.monotonic()
            while not paused and time.monotonic()-start<0.022:
                if bridge:bridge.poll(session.r)
                session.step()
            state="Paused" if paused else "Running"
            link=f"LAB 127.0.0.1:{args.port}" if bridge else "LAB off"
            title.config(text=f"{session.mode}   /   {session.name}     {state}     {link}")
            status.config(text=session.status())
            lcd.config(text="\n".join(x[:40].ljust(40) for x in session.r.m.screen()[:8]))
        except Exception as e:
            paused=True
            messagebox.showerror("Simulation paused",str(e))
        root.after(12,tick)
    def close():
        if bridge:bridge.close()
        session.close()
        root.destroy()
    root.protocol("WM_DELETE_WINDOW",close)
    tick()
    if args.seconds:root.after(int(args.seconds*1000),close)
    root.mainloop()


if __name__=="__main__":
    main()

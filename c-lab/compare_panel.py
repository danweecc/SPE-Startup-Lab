"""Three offline firmware paths in one Tk window, optional loopback LAB2."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import time
from autonomous import Pair,catalog
from unified import Unified,new_workspace,MODES
from bridge import SerialBridges, add_cat_ports, cat_ports
from settings_lab import pair_input
from build import build,image_file

class Session:
    def __init__(self,mode="AUTO",index=7,path=None,*,workspace=None,dark=False,clocks=None,events=False,rf_pickup=False):
        full=mode=="AUTO Full"
        self.workspace=None
        self.probe=None
        self.graphics=full or mode in ("AUTO LCD","AUTO dark")
        dark=mode=="AUTO dark" or (full and dark)
        if self.graphics:
            mode="AUTO"
        self.label="AUTO Full" if full else mode
        self.save_menu=mode=="AUTO SET"
        if self.save_menu:
            mode="AUTO"
        if full or mode in ("AUTO ATU","AUTO RF"):
            from probe_panel import PanelProbe
            self.probe=PanelProbe(index,dynamic=full or mode=="AUTO RF")
            mode="AUTO"
        self.rf_pickup=rf_pickup and mode=="AUTO"
        self.mode=mode
        self.temp=None
        self.ptt=0
        from quiet_observer import QuietObserver
        self.observer=QuietObserver()
        if mode=="Original":
            from timeline import fresh
            self.r=fresh(Path(path),{})
            self.name=Path(path).name
            return
        self.name=catalog()[index]["name"]
        if mode=="AUTO":
            if not all(image_file(str(j)+"auto").exists() for j in (1,2)):
                build(watch=True,autonomous=True)
            if self.graphics and not image_file("1graphic").exists():
                build(watch=True,autonomous=True,graphics=True)
            from pin_supply import Supply
            self.supply=self.probe or Supply(index)
            if full and workspace:
                from auto_workspace import Workspace
                self.workspace=Workspace(workspace,index,self.name)
            r=self.r=Pair(index,rf_pickup=self.rf_pickup,clocks=clocks,events=events,cold=full,restart=self.workspace.image if self.workspace else None,
                          journal=self.save_menu or bool(self.probe),graphics=self.graphics,dark=dark)
            r.advance(320,stimulus=self.supply)
            if self.graphics:self.observer.sample(r)
            if self.workspace: self.workspace.checkpoint(r.m)
            r.board=SimpleNamespace(live=True)
            r.io=SimpleNamespace(online=True,set=lambda *args:None)
        else:
            if not all(image_file(str(j)+"watch").exists() for j in (1,2)):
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
            r.advance(1,stimulus=self.supply,recover=True)
            if self.graphics:self.observer.sample(r)
            if self.workspace: self.workspace.checkpoint(r.m)
            return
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
        if self.graphics:
            from continuous import IO
            msg+=f"   |   RF {self.observer.state}   |   OC2 {r.m.c.get(IO+0x3220)/32:g}%   OC3 {r.m.c.get(IO+0x3420)/32:g}%"
        if self.rf_pickup:
            msg+=f"   |   RF pickup   route phase {r.get(130)}"
        return msg


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--profile",type=int,choices=range(37),default=7)
    parser.add_argument("--port",type=int,default=17332)
    parser.add_argument("--headless",action="store_true")
    parser.add_argument("--seconds",type=float,default=0)
    parser.add_argument("--full",action="store_true")
    parser.add_argument("--rf-pickup",action="store_true",help="AUTO counter pulses veto standby route changes. Start with zero input.")
    parser.add_argument("--sensors",action="store_true",help="Open the AUTO RF diagnostics window")
    parser.add_argument("--workspace",type=Path,help="Persistent AUTO Full EEPROM directory")
    parser.add_argument("--dark",action="store_true",help="Invert AUTO Full LCD")
    parser.add_argument("--clocks",nargs=2,type=float,metavar=("CPU1_PPM","CPU2_PPM"),
                        help="Use independent 8 MHz crystals in AUTO modes")
    parser.add_argument("--events",action="store_true",help="Split AUTO steps at timer and SPI completion edges")
    add_cat_ports(parser)
    args=parser.parse_args()
    def connect():
        return SerialBridges({"USB":args.port,**cat_ports(args)},
                             inject=None if session.mode=="Original" else pair_input)
    if args.events and not args.clocks:
        parser.error("--events requires --clocks CPU1_PPM CPU2_PPM")
    options=dict(rf_pickup=args.rf_pickup,workspace=args.workspace,dark=args.dark,events=args.events)
    if args.clocks:
        from oscillator import PLL
        options['clocks']=tuple(PLL(ppm=v) for v in args.clocks)
    full=args.full or args.workspace or args.dark
    session=Session("AUTO Full" if full else "AUTO",args.profile,**options)
    if args.headless:
        bridge=connect()
        start=time.monotonic()
        print("AUTO LAB2 ready",session.name,bridge.addresses(),flush=True)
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
    medium=label(bar,"",GOLD)
    def show_storage():
        medium.config(text="OFFLINE    /    "+(f"Persistent EEPROM   {session.workspace.path.name}"
                                               if session.workspace else "Temporary EEPROM"))
    show_storage()
    bar=row(root)
    mode=pick(bar,["AUTO","AUTO Full","AUTO ATU","AUTO RF","AUTO SET","AUTO LCD","AUTO dark","WATCH","Original"],12)
    profile=pick(bar,[x["name"] for x in catalog()],27)
    profile.current(args.profile)
    mode.current(1 if full else 0)
    bridge=None
    paused=False
    diagnostics=None

    def close_diagnostics():
        nonlocal diagnostics
        if diagnostics:
            diagnostics.win.destroy()
            diagnostics=None

    def show_diagnostics():
        nonlocal diagnostics
        if session.mode!='AUTO':
            messagebox.showinfo("RF diagnostics","Select and load an AUTO mode first.")
            return
        if not diagnostics:
            from sensor_window import SensorWindow
            diagnostics=SensorWindow(root)
            diagnostics.win.protocol("WM_DELETE_WINDOW",close_diagnostics)
        diagnostics.win.lift()

    def load():
        nonlocal session,bridge,paused
        path=None
        if mode.get()=="Original":
            path=filedialog.askopenfilename(title="Select your original SPE firmware")
            if not path:return
        try:
            new=Session(mode.get(),profile.current(),path,**options)
        except Exception as e:
            messagebox.showerror("Load failed",str(e))
            return
        close_diagnostics()
        if bridge:bridge.drop()
        session.close()
        session=new
        show_storage()
        paused=False
        ptt.current(0)
        freq.set("0" if session.rf_pickup else "7100")
        drive.set(0)
        if session.probe:
            probe_box.pack(fill="x",before=actions)
        else:
            probe_box.pack_forget()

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
    for name,k in [("INPUT",1),("ANT",4),("DISPLAY",12),("OPERATE",13),("CAT",14),("SET",17),("â—€",15),("â–¶",16)]:
        btn(bar,name,lambda k=k:press(k))
    bar=row(root)
    def adjust(cmd):
        if session.graphics:press(cmd)
        else:status.config(text="Select AUTO Full or AUTO LCD for display controls")
    for name,cmd in (("Contrast −",0xa8),("Contrast +",0xa9),("Light −",0xab),("Light +",0xac)):
        btn(bar,name,lambda cmd=cmd:adjust(cmd))
    bar=row(root)
    label(bar,"PTT")
    ptt=pick(bar,["Off","Input 1","Input 2"],10)
    ptt.current(0)
    label(bar,"Counter kHz")
    freq=tk.StringVar(value="0" if session.rf_pickup else "7100")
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
    probe_box=ttk.Frame(root)
    bar=row(probe_box)
    antenna=pick(bar,[f"ANT {i}" for i in range(1,7)],8)
    antenna.current(0)
    def assign(source):
        if session.r.get(109) or session.probe.on:
            messagebox.showerror("Load","Cancel tuning before changing the antenna load.")
            return
        try:
            session.probe.assign(antenna.current()+1,source)
        except (OSError,ValueError,KeyError,IndexError,OverflowError) as e:
            messagebox.showerror("Antenna load",str(e))
    def sweep():
        path=filedialog.askopenfilename(title="Antenna sweep",filetypes=[("S11 / impedance","*.s1p *.csv")])
        if path: assign(path)
    btn(bar,"Load sweep",sweep)
    btn(bar,"50 Î©",lambda:assign(50+0j))
    btn(bar,"82.8 + j27.4 Î©",lambda:assign(82.8145+27.4115j))
    btn(bar,"Tune / cancel",lambda:press(9))
    meter=label(row(probe_box),"",TEAL,10)
    history=tk.Label(probe_box,bg=CARD,fg=INK,font=("Consolas",10),justify="left",anchor="w",height=5)
    history.pack(fill="x")
    def toggle():
        nonlocal paused
        paused=not paused
    def lab():
        nonlocal bridge
        if bridge:
            bridge.close()
            bridge=None
        else:
            try:bridge=connect()
            except OSError as e:messagebox.showerror("LAB",str(e))
    bar=row(root)
    actions=bar
    if session.probe: probe_box.pack(fill="x",before=actions)
    btn(bar,"RF diagnostics",show_diagnostics)
    btn(bar,"Pause / resume",toggle)
    btn(bar,"Toggle SPE-dash LAB",lab)
    def tick():
        nonlocal paused
        try:
            start=time.monotonic()
            while not paused and time.monotonic()-start<0.022:
                if bridge:bridge.poll(session.r)
                session.step()
                if diagnostics:diagnostics.view.sample(session.r,bridge is not None)
            if diagnostics:diagnostics.render()
            state="Paused" if paused else "Running"
            link=f"LAB 127.0.0.1:{args.port}" if bridge else "LAB off"
            title.config(text=f"{session.label}   /   {session.name}     {state}     {link}")
            status.config(text=session.status())
            if session.probe:
                meter.config(text=session.probe.display(session.r))
                history.config(text="Time           Frequency    L       C     Side  ATU F/R   ANT F/R   SWR\n"+
                               "\n".join(list(session.probe.history)[-4:]))
            if session.graphics:
                bus=session.r.m.panel_bus
                from continuous import IO
                duty=tuple(session.r.m.c.get(IO+addr) for addr in (0x3220,0x3420))
                if getattr(lcd,'previous',None)!=(bus,bus.flips,duty):
                    from lab import pixels,font
                    # Illustrative tone curve with the stock default at unity.
                    contrast,light=duty[0]/2640,duty[1]/3200
                    lut=bytes(min(255,max(0,round((128+(n-128)*contrast)*(.2+.8*light)))) for n in range(256))
                    data=b"P6\n240 64\n255\n"+b"".join(pixels[v] for v in bus.d.raster(font)).translate(lut)
                    lcd.image=tk.PhotoImage(data=data,format="PPM").zoom(3,3)
                    lcd.config(image=lcd.image,text="",width=720,height=192)
                    lcd.previous=(bus,bus.flips,duty)
            else:
                lcd.previous=None
                lcd.config(image="",width=41,height=8,text="\n".join(x[:40].ljust(40) for x in session.r.m.screen()[:8]))
        except Exception as e:
            paused=True
            messagebox.showerror("Simulation paused",str(e))
        root.after(12,tick)
    def close():
        if bridge:bridge.close()
        session.close()
        root.destroy()
    root.protocol("WM_DELETE_WINDOW",close)
    if args.sensors:show_diagnostics()
    tick()
    if args.seconds:root.after(int(args.seconds*1000),close)
    root.mainloop()


if __name__=="__main__":
    main()

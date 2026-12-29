"""Antenna profiles survive restart on both stock and experimental boards."""
from pathlib import Path
from web_bundle import Lab

def check(stock):
    lab=Lab()
    def send(op,**data):
        return lab.handle(dict(op=op,**data),None,0,"")
    name="08_06_26_A_V3.pk2"
    if stock:
        image=next((Path(__file__).resolve().parents[1]/"firmware").rglob(name))
        lab.handle(dict(off=True),image.read_bytes(),0,name)
    else:
        send("experimental",profile=name)
    send("restart")
    send("sweep",ant=2,data="# MHz S RI R 50\n7.0 0.2 0\n7.3 0.2 0\n")
    def signal(ant):
        send("signal",khz=7140,watts=5,port=1,ant=ant,r=30,x=30,
             sweep=ant==2,enabled=True,ptt=True)
    signal(2)
    signal(1)
    for _ in range(2):
        s=send("restart")
        assert not s["ptt"] and not s["enabled"]
        loads=lab.r.plant.loads.profiles
        assert loads[1].impedance(7140)==30+30j
        assert abs(loads[2].impedance(7140)-75)<1e-6
        assert lab.sweeps[2] is loads[2]
        signal(2)
    print("Restart passed", "stock" if stock else "AUTO")

if __name__=="__main__":
    check(False)
    check(True)

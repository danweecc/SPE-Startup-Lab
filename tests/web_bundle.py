"""Smoke test the distributed AUTO pair with each catalogued EEPROM profile."""
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from web_lab import Lab,catalog,BUNDLED

def check(profile):
    lab=Lab()
    def send(op,**kw):
        return lab.handle(dict(op=op,**kw),None,0,"")
    send("stage",side=1,variant="1graphic",version=BUNDLED)
    send("stage",side=2,variant="2auto",version=BUNDLED)
    s=send("program",profile=profile)["state"]
    assert s["auto"] and s["live"] and s["name"]==profile,profile
    for _ in range(4):
        s=send("advance",ms=250)
    assert lab.r.g.get(110)==1 and s["ms"]>=1000,profile

if __name__=="__main__":
    for item in catalog():
        check(item["name"])
    print("AUTO reached standby on",len(catalog()),"profiles")

"""Strict replacement pair on temporary EEPROM workspaces only."""
from boot_client import decode
from concurrent.futures import ProcessPoolExecutor
from collections import deque
import csv
from pathlib import Path
from tempfile import TemporaryDirectory
import sys
from peer_trials import Unified, VirtualPA, new_workspace, uart, catalog
from serial_stress import frame
from single_reset import restart
from settings import transaction


def query(r):
    r.m.tx[1].clear()
    r.send(frame(0xa5))
    r.advance(6)
    b = bytes(r.m.tx[1])
    report=decode(b)
    main,peer,ms,phase,flags,mode,mask = report
    assert main==r.get(131) and peer==r.p.session and flags&1 and mask==3
    return report


def fixture(i,path,software_reset=False,watchdog_ms=0,framed_spi=False):
    new_workspace(path,i)
    r=Unified(path,True,strict=True,software_reset=software_reset,watchdog_ms=watchdog_ms,framed_spi=framed_spi)
    r.frequency(7100)
    r.features_on(2)
    r.advance(120)
    r.pa=VirtualPA(catalog()[i]["name"],8,.5,25,supervised=True)
    r.peer_board()
    r.advance(50)
    return r


def normal(i,path):
    r=fixture(i,path)
    old=transaction(path)[2]
    before=query(r)
    uart(r,13)
    r.advance(350)
    assert r.mode=="OPERATE" and r.get(1004)
    uart(r,10)
    start=r.time
    m,p=r.m,r.p
    notes=0
    sounding=False
    for k in range(5400):
        if k in (80,130,800,850):
            r.send(frame(0xa6))
        if k==260:
            r.send(frame(0xa7))
        if k==400:
            assert not r.get(945)
        if k==950:
            during=query(r)
            assert during[:2]==before[:2] and during[3]==1 and during[4]&2
        r.step()
        if r.m is not m:
            break
        if bool(r.get(179)) != sounding:
            sounding=not sounding
            notes+=int(sounding)
        assert r.mode=="OFF" and not r.get(960) and not r.get(992)
        assert r.board_status()["mask"]==3 and not (m.report()["permit"] or p.report()["permit"])
    assert r.m is not m and r.p is not p and r.mode=="HOLD" and notes==10,(i,r.mode,notes,r.get(941))
    delay=r.time-start
    after=query(r)
    assert after.change(before)=="both" and after.uptime_ms<before.uptime_ms
    r.frequency(7100)
    r.advance(160)
    assert r.mode=="STANDBY" and r.reset_reason=="warm"
    assert transaction(path)[2]==old==bytes(r.m.ee)
    return [catalog()[i]["name"],notes,delay,after[0]!=before[0],after[1]!=before[1],
            r.mode,r.board_status()["mask"],"unchanged"]


class Silent(deque):
    def append(self, value):
        pass


def inject(r,kind):
    if kind.startswith("reset"):
        restart(r,int(kind[-1]))
    elif kind=="no_cpu1":
        r.p.spi=Silent()
    else:
        r.m.spi=Silent()


def fault(i,path,phase,kind):
    r=fixture(i,path)
    if phase in ("drain","prepare","return"):
        uart(r,13)
        r.advance(350)
        uart(r,10)
        r.queue_wake()
        if phase in ("prepare","return"):
            for _ in range(5200):
                r.step()
                if r.get(941)==3:
                    break
            assert r.get(941)==3
        else:
            r.advance(30)
            assert r.get(1000)==4
    elif phase=="parked":
        r.panel_press(10)
        m,p=r.m,r.p
        r.send(frame(0xa6))
        r.advance(30)
        assert r.get(945) and r.mode=="OFF"
        r.send(frame(0xa7))
        r.advance(1750)
        assert r.m is m and r.p is p and r.mode=="OFF" and r.get(941)==2
        assert not r.get(945) and r.board_status()["mask"]==3
    elif phase=="startup":
        r.reset("power-on")
    elif phase=="off":
        uart(r,10)
        r.queue_wake()
    else:
        raise ValueError(phase)
    # On return inject at the boundary after reset, before qualification.
    if phase=="return":
        original=r.reset
        def cut(reason):
            original(reason)
            inject(r,kind)
        r.reset=cut
    else:
        inject(r,kind)
    locked=False
    try:
        for _ in range(160):
            r.step()
            assert not r.m.report()["permit"] and not r.p.report()["permit"]
            assert not r.get(992) and not r.get(960)
    except RuntimeError as exc:
        if str(exc)!="Paired startup unconfirmed":
            raise
        locked=True
    mask=(r.p.lines.get(1,0)>>14)&3
    held=(r.mode=="FAULT" or r.p.report()["fault"] or r.m.report()["fault"])
    assert held and mask==3 and not r.get(992) and not r.get(960), (i,kind,phase,r.mode,mask,r.get(943))
    return [catalog()[i]["name"],phase,kind,r.mode,mask,int(locked),r.m.report()["fault"],r.p.report()["fault"]]


def task(args):
    i,*trial=args
    with TemporaryDirectory() as td:
        path=Path(td)/"lab"
        return fault(i,path,*trial) if trial else normal(i,path)


if __name__=="__main__":
    matrix = "--faults" in sys.argv
    profiles = [7] if "--one" in sys.argv else range(len(catalog()))
    stages = sys.argv[sys.argv.index("--stages")+1:] if "--stages" in sys.argv else (
        "startup","off","drain","prepare","return")
    cases = ([(i,s,f) for s in stages for i in profiles for f in
              ("reset1","reset2","no_cpu1","no_cpu2")] if matrix else [(i,) for i in profiles])
    with ProcessPoolExecutor(10) as pool,open(sys.argv[1],"w",newline="") as stream:
        w=csv.writer(stream,lineterminator="\n")
        w.writerow(("build stage injected mode mask frozen fault1 fault2" if matrix else
                    "build tone_marks off_to_hold_ms new_cpu1_id new_cpu2_id final mask EEPROM").split())
        for row in pool.map(task,cases):
            w.writerow(row)
            stream.flush()

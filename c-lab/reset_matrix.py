"""Strict pair reset SFR campaign. No vendor loader, device or flash writer."""
from collections import deque
from concurrent.futures import ProcessPoolExecutor
import csv
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from warm_matrix import catalog, fixture, frame, query, transaction, uart
from lab import IO


class Cut(deque):
    hits = 0

    def append(self, w):
        if w >> 26 == 58 and w & (1 << 17):
            self.hits += 1
            return
        super().append(w)


def forbidden(*args):
    raise AssertionError("host coordinator called")


def trial(task):
    i, case = task
    with TemporaryDirectory() as td:
        path = Path(td)/"reset"
        r = fixture(i,path,True,32)
        r.reset = r._commit_wake = r._restart_guard = forbidden
        old = transaction(path)[2]
        r.ack_stuck = case=="busy"
        if case=="repeat":
            r.p.c.put(IO+0x5a30,124 if i==24 else 0)
        prior = query(r)
        plant = r.pa
        cut = None
        if case in ("drop_commit","drop_echo"):
            rx = r.p if case=="drop_commit" else r.m
            rx.spi = cut = Cut(rx.spi)
        delays = []
        for n in range(2 if case=="repeat" else 1):
            uart(r,13)
            r.advance(350)
            assert r.mode=="OPERATE" and r.get(1004)
            uart(r,10)
            master=r.p
            start = r.time
            r.send(frame(0xa6))
            if n:
                r.frequency(0)
            late = False
            for _ in range(4500):
                r.step()
                assert not r.m.report()["permit"] and not r.p.report()["permit"]
                assert r.board_status()["mask"]==3 and not r.get(992) and not r.get(960)
                assert plant is r.pa and not r.m.dispatch.watchdog and not r.p.dispatch.watchdog
                if case=="late_ptt" and not late and r.reset_events:
                    r.dual_ptt(2,1,2)
                    late=True
                if case=="repeat" and len(r.reset_events)==2*(n+1) and r.get(943):
                    delays.append(r.time-start)
                    break
                if r.mode=="FAULT":
                    break
            if case=="repeat":
                assert master.ack_frame.ticks==66*(9 if n else 125 if i==24 else 1)
                assert r.m.first_panel_address is not None and r.m.panel_low_cycles==0
                assert len(delays)==n+1 and r.mode=="HOLD"
                r.advance(110)
                if n:
                    assert r.mode=="HOLD"
                    r.frequency(7100)
                    r.advance(120)
                assert r.mode=="STANDBY" and r.get(1008)
                assert r.m.panel_low_cycles==0 and not any(r.wdt_trips)
                after=query(r)
                assert after.change(prior)=="both"
                assert after[:2]==tuple((v+1)&0xffffffff or 1 for v in prior[:2])
                assert all(core.c.get(0x90)==0 for core in (r.m,r.p))
                prior=after
                assert all(core.c.get(IO+0xf600)&64 for core in (r.m,r.p))
            else:
                r.advance(65)
                assert r.mode=="FAULT" and r.board_status()["mask"]==3,(r.mode,r.get(941),r.reset_events,r.m.report()["fault"],r.p.report()["fault"])
                assert not r.get(943) and not r.get(960) and not r.get(992)
                if cut is not None:
                    assert cut.hits
            assert transaction(path)[2]==bytes(r.m.ee)==old
        order="".join(str(cpu) for _,cpu,_ in r.reset_events)
        assert all(ev==("KEY0","KEY1","KEY2","ARM","READ") for _,_,ev in r.reset_events)
        assert order==dict(repeat="1212",drop_commit="",drop_echo="2",late_ptt="1",busy="")[case]
        gaps=[b[0]-a[0] for a,b in zip(r.reset_events[::2],r.reset_events[1::2])]
        return [catalog()[i]["name"],case,order or "none",max(gaps,default=""),
                max(delays,default=""),r.mode,r.board_status()["mask"],"unchanged"]


if __name__=="__main__":
    ids=[7] if "--one" in sys.argv else range(len(catalog()))
    tasks=[(i,c) for i in ids for c in ("repeat","drop_commit","drop_echo","late_ptt","busy")]
    with ProcessPoolExecutor(8) as pool, open(sys.argv[1],"w",newline="") as f:
        w=csv.writer(f,lineterminator="\n")
        w.writerow("build case reset_order max_gap_ms max_off_to_paired_ms mode mask eeprom".split())
        for t,job in [(t,pool.submit(trial,t)) for t in tasks]:
            try:
                w.writerow(job.result())
                f.flush()
            except Exception:
                print("failure",t,flush=True)
                raise

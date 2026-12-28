"""Paired replacement lab. No original code or physical I/O."""
import csv
import sys
from collections import deque
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory
from peer_trials import Unified, VirtualPA, new_workspace, uart, catalog


class WrongProfile(deque):
    def append(self, w):
        super().append(w ^ (1 << 14) if w >> 26 == 59 else w)


def refuse(r):
    try:
        r.standby_restart()
    except ValueError:
        return
    raise AssertionError("unsafe restart")


def run(i):
    name = catalog()[i]["name"]
    with TemporaryDirectory() as td:
        path = Path(td)/"bench"
        new_workspace(path, i)
        r = Unified(path, True, strict=True)
        r.frequency(7100)
        r.advance(150)
        r.pa = VirtualPA(name, 8, .5, 25, supervised=True)
        r.peer_board()
        r.advance(60)
        uart(r, 13)
        r.advance(350)
        assert r.mode == "OPERATE" and r.get(1004), name
        uart(r, 10)
        r.advance(100)
        assert r.mode == "OFF" and r.get(1000) == 4, name
        refuse(r)
        r.advance(2050)
        r.dual_ptt(2, 1, 2)
        refuse(r)
        r.dual_ptt(0, 1, 2)
        a,b = r.m,r.p
        r.standby_restart()
        assert r.m is not a and r.p is not b
        mode = r.mode
        r.frequency(7100)
        r.advance(150)
        assert r.mode == "STANDBY" and r.get(1008), name
        r.peer_board(temperature=0)
        r.advance(5)
        assert r.mode == "STANDBY"
        r.advance(40)
        thermal = r.board_status()["cause"]
        assert thermal == "thermal" and r.board_status()["mask"] == 3, (name,thermal)
        r = Unified(path, True, strict=True)
        r.frequency(7100)
        r.advance(150)
        r.pa = VirtualPA(name, 8, .5, 25, supervised=True)
        r.peer_board()
        r.advance(60)
        r.m.partner.spi = WrongProfile(r.m.partner.spi)
        r.advance(40)
        fault = r.board_status()
        assert fault["mask"] == 3 and r.mode in ("FAULT","HOLD"), (name,r.mode,fault)
        return [name, "blocked", "blocked", mode, "STANDBY", thermal, fault["cause"],r.mode]


if __name__ == "__main__":
    with ProcessPoolExecutor(6) as pool, open(sys.argv[1],"w",newline="") as f:
        w = csv.writer(f,lineterminator="\n")
        w.writerow("profile drain ptt2 restart frequency_valid AN0_loss mismatch mismatch_mode".split())
        for row in pool.map(run,range(len(catalog()))):
            w.writerow(row)
            f.flush()

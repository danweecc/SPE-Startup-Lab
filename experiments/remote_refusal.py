"""Compare REMOTE ON at boot and first assertion after boot but before OFF."""
import csv
import sys
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from core_matrix import jobs
from rx28 import configured


def trial(pair):
    job,when = pair
    r = configured(job,cat=True,tuner=True)
    r.board.schematic = True
    if when=="boot":
        r.io.set(4,True)
    with r.cores(False):
        r.advance(4500)
        r.io.set(4,True)
        r.advance(4900)
        r.command(0x0a)
        warning = screen = False
        for _ in range(8):
            r.advance(r.time+250)
            screen |= "POWER HELD BY REMOTE" in " ".join(r.m.screen())
            r.m.tx[1].clear()
            r.command(0x90)
            r.advance(r.time+150)
            buf = bytes(r.m.tx[1])
            i = buf.find(bytes.fromhex("aaaaaa43"))
            if i>=0:
                f = buf[i:i+76]
                warning |= len(f)==76 and sum(f[4:71])==int.from_bytes(f[71:73],"little") and f[67:68]==b"R"
        held = r.board.hold
        r.io.set(4,False)
        r.advance(r.time+4500)
    return [job[1],when,int(warning),int(screen),int(held),int(r.board.live),int(r.board.hold),
            next((t-8100 for t,s in r.board.events if s=="ON_ALIM released"),"")]


if __name__=="__main__":
    with ProcessPoolExecutor(5) as pool,open(sys.argv[2],"w",newline="") as f:
        w = csv.writer(f,lineterminator="\n")
        w.writerow("build asserted warning_R refusal_LCD hold_before_release live_after hold_after off_after_release_ms".split())
        for row in pool.map(trial,[(j,t) for j in jobs(Path(sys.argv[1])) for t in ("boot","after")]):
            w.writerow(row)
            f.flush()

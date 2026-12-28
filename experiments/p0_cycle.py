"""Verify stock P0 flag lifetime with coupled RF, detector and tuner models."""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from p0_override import S, configured, jobs
from timeline import apply


def trial(args):
    job, loss = args
    i, n = job[:2]
    r = configured(job, tuner=True)
    m = r.m
    cfg = m.rf
    assert int(S[i]["flag_ram"], 16) == cfg["enable"]

    def get(k):
        return m.c.get(cfg[k]) & 255

    with r.cores(False):
        r.advance(2800)
        if "CAT NONE" in str(m.screen()):
            r.advance(r.time + 9000)
        apply(r, "load", [[1000, 0, 0], [60000, 0, 0]], 7140, 10)
        p = r.plant
        if cfg["ptt_first"]:
            r.setptt(1)
            r.advance(r.time + 300)
            r.press(9)
        else:
            r.press(9)
            r.advance(r.time + 500)
            r.setptt(1)
        start = r.time
        first = clear = None
        codes = []
        states = []
        peak = 0
        while r.time - start < 8000:
            if first is not None and loss and r.time - start >= first + 40:
                p.drive.enabled = False
            r.step()
            peak = max(peak, p.forward)
            if not codes or codes[-1] != m.pots[0]:
                codes.append(m.pots[0])
            st = get("state")
            if get("enable"):
                if first is None:
                    first = r.time - start
                if not states or states[-1] != st:
                    states.append(st)
            elif first is not None:
                clear = r.time - start
                break
        r.setptt(0)
        r.advance(r.time + 600)
        return [
            n,
            loss,
            first,
            clear,
            get("enable"),
            round(peak, 2),
            " ".join(map(str, codes)),
            " ".join(map(str, states[:24])),
        ]


if __name__ == "__main__":
    with ProcessPoolExecutor(6) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build drop enable_ms cleared_ms flag_after_release peak_W P0 states_first24".split()
        )
        for row in pool.map(
            trial, [(j, v) for j in jobs(Path(sys.argv[1])) for v in (False, True)]
        ):
            w.writerow(row)
            f.flush()

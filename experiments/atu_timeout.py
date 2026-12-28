"""Stock ATU carrier-loss windows and cleanup. Private in-memory fixtures only."""

import csv
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from fw import dis
from p0_override import S, configured, jobs
from timeline import apply


def locate(i, a):
    d = dis(a)
    en = int(S[i]["flag_ram"], 16)
    x = min(
        x
        for x, v in d.items()
        if v.startswith("sb $zero") and v.endswith(hex(en - 0x8170) + "($gp)")
    )
    helper = (
        int(
            Counter(
                v
                for y in range(x + 256, x + 1584, 4)
                if (v := d.get(y, "")).startswith("jal ")
            )
            .most_common(1)[0][0]
            .split()[1],
            16,
        )
        & 0x7FFFF
    )
    return d, x, helper


def trial(args):
    job, restore = args
    i, n, a, _ = job
    d, x, h = locate(i, a)
    addr = lambda pc: 0x8170 + int(d[pc].split(", ")[1].split("(")[0], 0)
    j = next(k for k in range(h + 4, h + 140, 4) if d[k].startswith("lbu "))
    win, retry = addr(h), addr(j)
    threshold = int(
        next(d[k] for k in range(h, j, 4) if d[k].startswith("sltiu ")).split()[-1], 0
    )
    size = int(
        next(d[k] for k in range(j, j + 32, 4) if ", $zero, 0x" in d[k]).split()[-1], 0
    )
    timers = [k for k in range(x, x + 300, 4) if d[k].endswith(", 0xbb8")]
    assert len(timers) == 4, (i, timers)
    r = configured(job, tuner=True)
    m = r.m

    def byte(loc):
        return m.c.get(loc) & 255

    def network():
        q = m.i2c.decode()
        return "/".join(str(q[k]) for k in ("L", "C", "C_IN", "C_OUT"))

    with r.cores(False):
        r.advance(2800)
        if "CAT NONE" in str(m.screen()):
            r.advance(r.time + 9000)
        apply(r, "load", [[1000, 0, 0], [60000, 0, 0]], 7140, 10)
        p = r.plant
        if m.rf["ptt_first"]:
            r.setptt(1)
            r.advance(r.time + 300)
            r.press(9)
        else:
            r.press(9)
            r.advance(r.time + 500)
            r.setptt(1)
        start = r.time
        first = drop = clear = None
        states = []
        decs = []
        prev = None
        initial = network()
        m.changes.clear()
        while r.time - start < 10000:
            t = r.time - start
            if first is not None and t >= first + 40:
                if drop is None:
                    drop = t
                p.drive.enabled = bool(restore and t >= drop + restore)
            r.step()
            t = r.time - start
            if byte(m.rf["enable"]):
                if first is None:
                    first = t
                st = byte(m.rf["state"])
                if not states or st != states[-1][0]:
                    states.append((st, t))
                v = byte(retry)
                if drop is not None and prev is not None and v == prev - 1:
                    decs.append(t)
                prev = v
            elif first is not None:
                clear = t
                break
        end = network()
        r.setptt(0)
        r.advance(r.time + 600)
        writes = set(k for _, k, *_ in m.changes if int(k, 16) >= 65536)
        return [
            n,
            restore,
            hex(h),
            hex(win),
            hex(retry),
            threshold,
            size,
            " ".join(map(hex, timers)),
            first,
            drop,
            len(decs),
            decs[0] if decs else None,
            decs[-1] if decs else None,
            clear,
            " ".join(f"{v}@{t}" for v, t in states[:32]),
            initial,
            end,
            network(),
            len(writes),
        ]


if __name__ == "__main__":
    with ProcessPoolExecutor(7) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "build resume_after_ms helper window_ram retry_ram cutoff reload timer_sites enabled_ms drop_ms decrements first_retry last_retry cleared_ms states initial at_clear after_release unique_high_writes".split()
        )
        for row in pool.map(
            trial,
            [(job, v) for job in jobs(Path(sys.argv[1])) for v in (0, 1000, 4000)],
        ):
            w.writerow(row)
            f.flush()

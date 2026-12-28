"""Isolate CAT selection from data traffic during a held handover."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from settings import choices, edit_image
from switch_study import rig

from checkpoint import Checkpoint
from core_matrix import jobs


def run(job, delay=0, sweep=False, zoom=False, stages=False, drop=False):
    i, n, *_ = job
    from unicorn.mips_const import UC_MIPS_REG_GP

    from fw import dis

    d = dis(job[3])
    (release,) = [
        k
        for k, v in d.items()
        if v.startswith("lui $a0, 0x4000")
        and d[k - 4].startswith("jal ")
        and d[k + 8].endswith(", 0xa")
    ]
    off = next(
        int(d[k].split(", ")[1].split("(")[0], 0)
        for k in range(release - 600, release, 4)
        if d[k].startswith("sb $zero, -") and d[k - 4].startswith("jal ")
    )
    out = []
    for item in choices(i):
        radio = item["radio"]
        if zoom and radio != "ICOM":
            continue
        if sweep and radio == "KENWOOD":
            continue
        if delay and radio != "NONE":
            continue
        if radio not in ("NONE", "ICOM", "KENWOOD"):
            continue
        cfg = dict(radio=radio, model=item["model"], option=item["option"])
        if item["baud_index_offset"]:
            cfg["baud"] = 9600
        r = rig(job)
        m, p = r.m, r.p
        if stages:
            from spi_arbitration import Monitor

            mon = Monitor()
            mon.setup(job, r)
        m.ee[:] = edit_image(i, bytes(m.ee), dict(cat1=cfg, cat2=cfg))[0]
        m.adc[5] = p.adc[0] = p.adc[8] = 75
        p.adc[1:3] = [500, 512 if n.endswith(("pk4", "pk5")) else 0]
        with r.cores(False):
            r.advance(2800)
            if "CAT NONE" in " ".join(m.screen()):
                r.advance(9000)
            if "Standby" in " ".join(m.screen()):
                r.press(13, hold=75)
                r.advance(r.time + 800)
            if delay:
                r.advance(r.time + delay)
            loc = (p.u.reg_read(UC_MIPS_REG_GP) + off) & 65535
        if sweep:
            snap = Checkpoint(r)
            shifts = [0, 2, 4, 32] if zoom else range(0, 101, 2)
            if stages:
                with (
                    Path(__file__).resolve().parents[1]
                    / "hardware/rf-study/peersweep.csv"
                ).open() as f:
                    shifts = sorted(
                        {0}
                        | {
                            int(x["shift"])
                            for x in csv.DictReader(f)
                            if x["build"] == n
                            and x["radio"] == radio
                            and x["inhibit"] == "1"
                        }
                    )
                ne, np = len(mon.events), len(mon.pops)
            for shift in shifts:
                if stages:
                    del mon.events[ne:]
                    del mon.pops[np:]
                snap.restore()
                with r.cores(False):
                    if shift:
                        r.advance(r.time + shift)
                    if zoom:
                        r.delta = 360
                    r.setptt(2)
                    start = r.time
                    msg = []
                    release = peer = first = None
                    while r.time - start < 80:
                        if (
                            drop
                            and p.spi
                            and p.spi[0] >> 26 == 35
                            and not (p.spi[0] & 1)
                        ):
                            p.spi[0] = 0
                        r.step()
                        now = r.time - start
                        if r.trace and r.trace[-1][1] == r.time:
                            a = r.trace[-1][2]
                            if a >> 26 == 35:
                                msg.append(f"{now}/{a & 1}")
                            if a >> 26 == 48 and release is None:
                                release = now
                                peer = p.u.mem_read(loc, 1)[0]
                        mask = p.lines.get(1, 0) >> 14 & 3
                        if first is None and mask != 3:
                            first = mask
                    if stages:

                        def last(events, side, tag):
                            return max(
                                (
                                    us / 1000 - start
                                    for us, s, w in events
                                    if s == side
                                    and w >> 26 == tag
                                    and (tag != 35 or not w & 1)
                                    and us / 1000 - start <= (release or 80)
                                ),
                                default=None,
                            )

                        pushes = [(us, s, w) for us, s, h, k, w in mon.events]
                        pops = [(us, s, w) for _, us, s, h, w in mon.pops]
                        out.append(
                            [
                                n,
                                radio,
                                shift,
                                last(pushes, 1, 16),
                                last(pushes, 0, 35),
                                last(pops, 0, 35),
                                " ".join(msg),
                                release,
                                peer,
                                mask,
                            ]
                        )
                        continue
                    out.append(
                        [
                            n,
                            radio,
                            shift,
                            " ".join(msg),
                            release,
                            peer,
                            first,
                            mask,
                            1 + (m.lines.get(3, 0) >> 7 & 1),
                        ]
                    )
            continue
        with r.cores(False):
            for mask in (2, 3, 1, 0):
                r.setptt(mask)
                start = r.time
                old = None
                while r.time - start < 450:
                    r.step()
                    a, b = (
                        r.trace[-1][2:4]
                        if r.trace and r.trace[-1][1] == r.time
                        else (0, 0)
                    )
                    s = (
                        p.lines.get(1, 0) >> 14 & 3,
                        1 + (m.lines.get(3, 0) >> 7 & 1),
                        m.lines.get(5, 0) >> 1 & 1,
                        p.u.mem_read(loc, 1)[0],
                    )
                    if (
                        old != s
                        or b >> 26 == 16
                        or a >> 26 in (35, 48)
                        or r.time - start == 450
                    ):
                        out.append(
                            [
                                n,
                                radio,
                                item["option"],
                                mask,
                                r.time - start,
                                b & 3 if b >> 26 == 16 else "",
                                hex(a) if a >> 26 == 48 else "",
                                hex(a) if a >> 26 == 35 else "",
                                hex(loc),
                                *s,
                            ]
                        )
                    old = s
    return out


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(6) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        zoom = "--zoom" in sys.argv
        stages = "--stages" in sys.argv
        sweep = "--sweep" in sys.argv or zoom or stages
        w.writerow(
            "build radio shift request_ms old_enqueue_ms old_pop_ms updates release peer inhibit".split()
            if stages
            else "build radio shift updates release peer first inhibit input".split()
            if sweep
            else "build radio option ptt ms tag16 tag30hex tag23hex loc inhibit input RF1 peer".split()
        )
        from functools import partial

        for data in pool.map(
            partial(
                run,
                sweep=sweep,
                zoom=zoom,
                stages=stages,
                drop="--drop" in sys.argv,
                delay=int(sys.argv[3]) if len(sys.argv) > 3 and not sweep else 0,
            ),
            jobs(Path(sys.argv[1])),
        ):
            w.writerows(data)
            f.flush()

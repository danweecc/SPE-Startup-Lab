"""Stock SO2R conflicts. All stimuli are internal to the virtual pair."""

import csv
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from two_radios import response, rig, trial

from checkpoint import Checkpoint
from core_matrix import jobs
from rf_gate import state

HEADER = "build mode toggle selected lead skew_us phase us ptt tag16 inhibit alc input RF1 KIN KOUT RF0 RA7 L C side filter ant CPU1_RG13 CPU2_RG13 OC1 OC2".split()


def run(job, long=False, split=False, single=False):
    name = job[1]
    out = []
    for enabled in (True,) if long else (False, True):
        mode, image = trial(job, image_only=True, enabled=enabled)
        assert mode in ("on", "off", "absent"), (name, mode)
        if mode == "absent" and enabled:
            break
        r = rig(job)
        m, p = r.m, r.p
        m.ee[:] = image
        if single:
            addr = 0x8105 + (2 * m.rf["bands"] if m.rf["bank"] is None else 0)
            assert m.ee[addr - 1] == 0x21 and m.ee[addr] & 0x30 == 0, (name, m.ee[addr])
            m.ee[addr] |= 0x10
        if split:
            bands = m.rf["bands"]
            grid = 0x8001 if job[0] == 24 else 0x8100
            for side in range(2):
                for band in range(bands):
                    addr = grid + 2 * (side * bands + band)
                    m.ee[addr : addr + 2] = bytes([2 if band == 2 else 1, 0])
        m.adc[5] = p.adc[0] = p.adc[8] = 75
        p.adc[1:3] = [500, 512 if name.endswith(("pk4", "pk5")) else 0]

        def cat():
            for idx, f in enumerate((14060, 7140)):
                r.send(response("ICOM", f), 1 - idx, True)

        with r.cores(False):
            r.advance(2800)
            if "Standby" not in " ".join(m.screen()):
                r.press(13, hold=75)
                r.advance(r.time + 850)
            for _ in range(6):
                cat()
                r.advance(r.time + 150)
            r.press(13, hold=75)
            r.advance(r.time + 700)
        toggled = False
        rx = Checkpoint(r)
        for lead, skew in (
            [(0, 0), (0, 0)]
            if long
            else [
                (0, 0),
                (1, 250),
                (2, 250),
                (1, 1000),
                (2, 1000),
                (1, 100000),
                (2, 100000),
                (0, 0),
            ]
        ):
            # The last tie starts after an explicit INPUT toggle.
            rx.restore()
            with r.cores(False):
                quiet = long and toggled
                toggle = int(not long and lead == 0 and toggled)
                if toggle:
                    r.press(1, hold=75)
                    r.advance(r.time + 700)
                if lead == 0:
                    toggled = True
                selected = 1 + (m.lines.get(3, 0) >> 7 & 1)
                origin = r.elapsed
                mark = r.n
                old = None

                def phase(label, mask, duration):
                    nonlocal mark, old
                    r.setptt(mask)
                    start = r.elapsed
                    while r.elapsed - start < duration * 36:
                        t = (r.elapsed - start) // 36
                        if t % 150000 == 0 and label != "lead":
                            cat()
                        r.delta = 360 if t < 10000 else 9000
                        which = m.lines.get(3, 0) >> 7 & 1
                        m.adc[:5] = (
                            [180, 8, 180, 8, 186 if which == 0 else 147]
                            if not quiet and (mask >> which) & 1
                            else [0] * 5
                        )
                        r.step()
                        msg = ""
                        if mark != r.n:
                            mark = r.n
                            w = r.trace[-1][3]
                            if w >> 26 == 16:
                                msg = str(w & 3)
                        pins = (
                            p.lines.get(1, 0) >> 14 & 3,
                            m.lines.get(6, 0) & 3,
                            1 + (m.lines.get(3, 0) >> 7 & 1),
                            *state(r, name.endswith("pk1")),
                            m.lines.get(6, 0) >> 13 & 1,
                            p.lines.get(6, 0) >> 13 & 1,
                            p.c.get(0x1F803020) & 65535,
                            p.c.get(0x1F803220) & 65535,
                        )
                        if (
                            not t
                            or msg
                            or pins != old
                            or r.elapsed - start == duration * 36
                        ):
                            out.append(
                                [
                                    name,
                                    mode,
                                    toggle,
                                    selected,
                                    lead,
                                    skew,
                                    label,
                                    (r.elapsed - origin) // 36,
                                    mask,
                                    msg,
                                    *pins,
                                ]
                            )
                        old = pins

                if lead:
                    phase("lead", lead, skew)
                phase("both", 3, 300000)
                phase("remaining", 1 if lead == 2 else 2, 3000000 if long else 500000)
                if long:
                    last = out[-1]
                    last.extend([int(quiet), " ".join(" ".join(m.screen()).split())])
                    out[:] = [v for v in out if len(v) > len(HEADER)]
                phase("release", 0, 80000)
        if mode == "absent":
            break
    return [v for v in out if len(v) > len(HEADER)] if long else out


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    with ProcessPoolExecutor(8) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        from functools import partial

        long = "--long" in sys.argv
        w.writerow(HEADER + (["quiet", "lcd"] if long else []))
        for v in pool.map(
            partial(
                run,
                long=long,
                split="--split" in sys.argv,
                single="--single" in sys.argv,
            ),
            jobs(Path(sys.argv[1])),
        ):
            w.writerows(v)
            f.flush()

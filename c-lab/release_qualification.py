"""Fault injection on AUTO's virtual SPI wire. Never connects to an amplifier."""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from active_faults import keyed
from autonomous import catalog

CASES = (
    "bad_echo",
    "high_epoch",
    "lost_routes",
    "previous_tx",
    "no_prepare",
    "wrong_input",
    "wrong_level",
    "no_readback",
    "jump",
    "route_change",
    "both_ptt",
    "withdraw",
    "brownout_adc",
    "adc_stall",
    "duplicate",
    "reverse",
    "silence",
    "one_missing",
    "wrap",
)


def trial(task):
    i, case = task
    r = keyed(i, register_timing=True)
    saved = bytes(r.m.ee)

    def mask():
        return r.p.lines[1] >> 14 & 3

    assert mask() == 1
    for _ in range(12):
        old = r.wire.frame[1]
        if old >> 26 == 60 and old & 8:
            break
        r.advance(1)
    assert old >> 26 == 60 and old & 8 and old & (1 << 25)
    rekey = case in ("previous_tx", "no_prepare")
    if rekey:
        r.p.port[5] = 4096
        r.advance(200)
        assert mask() == 3 and not r.contacts()
        r.p.port[5] = 0
    if case == "both_ptt":
        r.p.port[3] = 0
    if case == "brownout_adc":
        r.p.adc[1] = 0
    if case == "adc_stall":
        r.p.adc_stalled = True
    start = r.wire.start
    edits = grants = wraps = 0
    last = None
    withheld = False

    def inject():
        nonlocal edits, grants, last, wraps, withheld
        start()
        if not r.wire.remaining:
            return
        a, w = r.wire.frame
        edited = w
        if case == "bad_echo" and a >> 26 == 16:
            edits += 1
            r.wire.frame = (a ^ (1 << 18), w)
        if case == "lost_routes" and w >> 26 == 59:
            edited = 0
        elif case == "silence":
            edited = 0
        elif case == "route_change" and w >> 26 == 59 and not edits:
            edited = (w & ~15) | ((w & 15) % 6 + 1)
        elif w >> 26 == 60:
            if not w & 8:
                if case == "no_prepare" and not grants:
                    # Deliver the muted intent with an obsolete owner echo.
                    edited = w ^ (1 << 16)
            else:
                grants += 1
                if case == "bad_echo" and edits and not w & (1 << 25):
                    # CPU1 itself withheld proof after the bad return frame.
                    withheld = True
                seq = (w >> 8) & 255
                if last == 255 and seq == 0:
                    wraps += 1
                last = seq
                if case == "previous_tx" and grants == 1:
                    # Align the sequence to exercise transaction rejection alone.
                    assert (old ^ w) & 0xFF00C0
                    edited = (old & ~0xFF00) | (w & 0xFF00)
                elif case == "duplicate":
                    edited = old
                elif case == "reverse":
                    edited = (old & ~0xFF00) | ((((old >> 8) - grants) & 255) << 8)
                elif not edits:
                    if case == "one_missing":
                        edited = 0
                    elif case == "jump":
                        edited = (w & ~0xFF00) | (((seq + 6) & 255) << 8)
                    else:
                        edited = w ^ {
                            "high_epoch": 1 << 6,
                            "wrong_input": 4,
                            "wrong_level": 1,
                            "no_readback": 1 << 25,
                            "withdraw": 8,
                        }.get(case, 0)
        if edited != w:
            edits += 1
            r.wire.frame = (a, edited)

    r.wire.start = inject
    good = case in ("one_missing", "wrap")
    first = None
    for tick in range(1, (610 if case == "wrap" else 180 if rekey else 54) + 1):
        r.advance(1, recover=True)
        m = mask()
        assert m in (1, 3), (task, tick, m)
        if m == 3 and first is None:
            first = tick / 2
        if rekey or first is not None:
            assert m == 3, (task, tick, "unexpected release")
    if case not in ("both_ptt", "brownout_adc", "adc_stall", "wrap"):
        assert edits, (task, grants)
    if rekey:
        assert grants, task
    if good:
        assert first is None and not r.p.report()["fault"], task
        if case == "wrap":
            assert wraps, task
    else:
        if case == "bad_echo":
            assert withheld, task
        limit = 12 if case == "lost_routes" else 8
        assert first is not None and first <= limit, (task, first)
        if case in ("duplicate", "reverse", "silence"):
            assert first <= 3 and r.p.report()["fault"] & 1, (task, first)
    assert saved == bytes(r.m.ee), task
    return [
        i,
        catalog()[i]["name"],
        case,
        edits,
        grants,
        wraps,
        None if rekey else first,
        mask(),
        r.p.report()["fault"],
    ]


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Requires assertions")
    ids = [int(sys.argv[2])] if len(sys.argv) > 2 else range(37)
    with ProcessPoolExecutor(7) as pool, open(sys.argv[1], "w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(
            "id build case changed_frames grants wraps mute_ms final_mask cpu2_fault".split()
        )
        for row in pool.map(trial, [(i, c) for i in ids for c in CASES]):
            writer.writerow(row)
            f.flush()

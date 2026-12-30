"""Observe the stock 1.5K PTT timer. No guest RAM writes or firmware modifications."""

import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import struct

from normal_ops import stock_fixture, catalog, STEPS, response, resolve, load, ROOT
from unicorn import UC_HOOK_MEM_WRITE
from unicorn.mips_const import (
    UC_MIPS_REG_GP,
    UC_MIPS_REG_PC,
    UC_MIPS_REG_RA,
    UC_MIPS_REG_T7,
    UC_MIPS_REG_T8,
    UC_MIPS_REG_T9,
    UC_MIPS_REG_S0,
)

# CPU1 instruction offsets for ADDIU +1500 and selector-change SB.
OLD = {20: (0x2CA0, 0x14708), 31: (0x2C9C, 0x14D64), 29: (0x2CA0, 0x14BE0)}
IDS = [20, 31, 29, 32, 33, 30, 3, 21, 22, 23, 2, 36, 8]
# Test frequency in kHz, gap before OP, OP to PTT, CPU2 AN1.
# Single-input controls leave input 1 selected and change it at step 9.
CASES = {
    "single_same": (7140, 400, 400, 500),
    "single_near": (7141, 400, 400, 500),
    "single_inband": (7290, 400, 400, 500),
    "single_cross": (14200, 400, 400, 500),
    "original": (14200, 400, 400, 500),
    "same": (7140, 400, 400, 500),
    "near": (7141, 400, 400, 500),
    "inband": (7290, 400, 400, 500),
    "wait_before_op": (14200, 1000, 400, 500),
    "short_before_op": (14200, 200, 800, 500),
    "later_op": (14200, 400, 800, 500),
    "zero_an1": (14200, 400, 400, 0),
    "nominal_an1": (14200, 400, 400, 614),
}


def pc(u):
    return hex(u.reg_read(UC_MIPS_REG_PC))


def trial(job):
    i, case = job
    f2, gap, wait, adc = CASES[case]
    r = stock_fixture(i)
    m = r.m
    r.p.adc[1] = adc
    row = dict(
        id=i,
        name=catalog()[i]["name"],
        case=case,
        test_khz=f2,
        before_op=gap,
        after_op=wait,
        an1=adc,
    )
    with r.cores(False):
        r.advance(2800)
        if "CAT NONE" in " ".join(m.screen()):
            r.advance(r.time + 9000)
        r.press(13, hold=75)
        r.advance(r.time + 450)
        u = m.c.u
        if i in OLD:
            a, _ = load(resolve(catalog()[i], [ROOT / "firmware"]))
            add, setter = OLD[i]

            def offset(x):
                return (
                    u.reg_read(UC_MIPS_REG_GP) + struct.unpack_from("<h", a, x)[0]
                ) & 0xFFFF

            assert struct.unpack_from("<H", a, add)[0] == 1500
            timer = offset(add + 4)
            flag = offset(setter)

            def observe(uc, op, addr, size, value, ctx):
                if value and j >= 7:
                    row.pop("clear_pc", None)
                    row.pop("clear_ms", None)
                    row.update(
                        set_pc=pc(uc),
                        set_ms=r.time,
                        old_value=uc.reg_read(
                            UC_MIPS_REG_S0 if i == 20 else UC_MIPS_REG_T9
                        ),
                        new_value=uc.reg_read(
                            UC_MIPS_REG_T7 if i == 20 else UC_MIPS_REG_T8
                        ),
                    )
                elif not value and "set_pc" in row and "clear_pc" not in row:
                    row.update(clear_ms=r.time, clear_pc=pc(uc))

            u.hook_add(UC_HOOK_MEM_WRITE, observe, begin=flag, end=flag)
            stamp = offset({20: 0x15A3C, 31: 0x160D4, 29: 0x15F70}[i])

            def timebase(uc, op, addr, size, value, ctx):
                if "start" not in row:
                    row.update(last_stamp_ms=r.time, stamp_pc=pc(uc))

            u.hook_add(UC_HOOK_MEM_WRITE, timebase, begin=stamp, end=stamp + 3)

        def lat(uc, op, addr, size, value, ctx):
            if not value & 2 and "start" in row and "rf1_pc" not in row:
                row.update(rf1_pc=pc(uc), link=hex(uc.reg_read(UC_MIPS_REG_RA)))

        u.hook_add(UC_HOOK_MEM_WRITE, lat, begin=0x1F886160, end=0x1F886163)
        for j, key in enumerate(STEPS[:11]):
            single = case.startswith("single")
            if key < 100 and not (single and key == 1):
                r.press(key, hold=75)
            frames = [
                (1, f2 if single and j >= 9 else 7140),
                (0, 7140 if single or j < 8 else f2),
            ]
            for ch, f in frames:
                r.send(response("ICOM", f), ch, True)
            r.advance(r.time + (gap if j == 9 else wait if j == 10 else 400))
        row.update(start=r.time)
        if i in OLD:
            row.update(flags=bytes(m.c.ram[flag - 4 : flag + 1]).hex())
        r.setptt(1)
        for ch, f in frames:
            r.send(response("ICOM", f), ch, True)
        for t in range(1, 2001):
            r.advance(row["start"] + t / 2)
            if i in OLD and t <= 8:
                row["tick" + str(t)] = struct.unpack_from("<H", m.c.ram, timer)[0]
            if "kin" not in row and m.lines[3] & 64:
                row["kin"] = t / 2
            if not m.lines[5] & 2 and "rf1" not in row:
                row["rf1"] = t / 2
            row["rb_mask"] = (r.p.lines[1] >> 14) & 3
            if "rf1" in row and (r.p.lines[1] >> 14) & 3 == 1:
                row["release"] = t / 2
                break
    validate(row)
    return row


def validate(row):
    """Check the timer directly, including the decrement in the branch delay slot."""
    assert row.get("rf1_pc") and row["kin"] <= row["rf1"], row
    if row["id"] in OLD:
        pending = bool(int(row["flags"], 16))
        assert row["tick3"] == 11 and row["tick4"] == 10 + 1500 * pending, row
        assert row["rf1"] == 7 + 750 * pending, row
    elif row["case"] == "original":
        assert row["rf1"] < 10, row


def check(job):
    from autonomous import Pair

    i, kind = job
    r = Pair(i, cold=True, rf_pickup=True)

    def cat(f):
        r.p.rx[1].extend(response("ICOM", f))

    r.advance(350)
    cat(7140)
    r.advance(240)
    r.key(13)
    r.advance(25)
    assert r.get(960)

    def rail():
        r.p.adc[1] = round((320, 380, 480)[r.get(960) - 1] / 0.782)

    if kind != "rail":
        rail()
        r.advance(200)
        cat(14200)
        r.advance(36 if kind == "route" else 270)
    initial = r.get(110), r.get(1000), r.get(108), r.m.report()["state"]
    r.p.port[5] = 0
    t = r.n
    tr = r.trace(16)
    rail()
    tr += r.trace(220)

    def first(index, value):
        return next(((n - t) / 2 for n, *v in tr if v[index] == value), None)

    if kind != "settled":
        assert all((c, b, m) == (0, 1, 3) for _, c, b, m in tr) and r.get(110) == 7, (
            job,
            initial,
            tr,
        )
    else:
        assert tr[-1][1:] == (3, 0, 1) and r.get(110) == 3, (job, initial, tr)
    r.p.port[5] = 4096
    r.advance(250)
    cat(14200 if kind != "rail" else 7140)
    r.advance(180)
    r.p.port[5] = 0
    end = r.trace(150)[-1]
    assert end[1:] == (3, 0, 1) and not r.m.report()["fault"], (job, end)
    return [
        i,
        kind,
        *initial,
        first(0, 1),
        first(0, 3),
        first(1, 0),
        first(2, 1),
        *end[1:],
    ]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("csv", type=Path)
    p.add_argument("--workers", type=int, default=6)
    p.add_argument(
        "--auto",
        action="store_true",
        help="Run the independent AUTO early PTT checks instead",
    )
    args = p.parse_args()
    if not __debug__:
        raise RuntimeError("Enable assertions")
    args.csv.parent.mkdir(parents=True, exist_ok=True)
    if args.auto:
        with ProcessPoolExecutor(args.workers) as pool, args.csv.open(
            "w", newline=""
        ) as out:
            w = csv.writer(out, lineterminator="\n")
            w.writerow(
                "id case mode rail_state khz route_state kout_ms kin_ms rf1_ms release_ms rekey_contacts rekey_rf1 rekey_mask".split()
            )
            w.writerows(
                pool.map(
                    check, [(i, k) for i in IDS for k in ("rail", "route", "settled")]
                )
            )
        raise SystemExit
    jobs = [
        (i, c)
        for i in IDS
        for c in CASES
        if i in (*OLD, 32) or c in ("original", "same", "single_inband", "single_same")
    ]
    with ProcessPoolExecutor(args.workers) as pool:
        rows = list(pool.map(trial, jobs))
    with args.csv.open("w", newline="") as out:
        w = csv.DictWriter(
            out,
            fieldnames=list(dict.fromkeys(k for r in rows for k in r)),
            lineterminator="\n",
        )
        w.writeheader()
        w.writerows(rows)

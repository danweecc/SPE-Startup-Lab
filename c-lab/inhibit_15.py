"""Trace both stock processor applications in the offline 1.5K fixture."""

import argparse
import csv
import hashlib
import struct
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from rf1_delay import IDS
from normal_ops import STEPS, ROOT, catalog, load, resolve, response, stock_fixture
from checkpoint import Checkpoint
from unicorn import UC_HOOK_MEM_WRITE
from unicorn.mips_const import UC_MIPS_REG_GP, UC_MIPS_REG_PC, UC_MIPS_REG_RA

RELEASE = 0xC0000000
PORTB = 0x1F886050


def receiver(i, cpu):
    item = catalog()[i]
    _, image = load(resolve(item, [ROOT / "firmware"]))
    words = struct.unpack("<%dI" % (len(image) // 4), image)
    # Find the tag compare and verify its two byte loads and port masks.
    (j,) = [
        j
        for j, w in enumerate(words[:-30])
        if w in (0x3C0DC000, 0x3C0EC000)
        and words[j + 2] >> 16 == 0x9386
        and words[j + 18] >> 16 == 0x9383
    ]
    assert words[j + 21] == 0x24054000 and words[j + 26] == 0x34058000
    gp = cpu.c.u.reg_read(UC_MIPS_REG_GP)

    def slot(n):
        return (gp + words[j + n]) & 65535

    return dict(
        id=i,
        build=item["name"],
        sha256=hashlib.sha256(image).hexdigest(),
        tag_pc=hex(0x9D000000 + 4 * j),
        call_pc=hex(0x9D000000 + 4 * (j + 27)),
        select_ram=hex(slot(2)),
        operate_ram=hex(slot(18)),
    )


def run(i):
    r = stock_fixture(i)
    p, m = r.p, r.m
    with r.cores(False):
        r.advance(2800)
        if "CAT NONE" in " ".join(m.screen()):
            r.advance(r.time + 9000)
        r.press(13, hold=75)
        r.advance(r.time + 450)
        for j, key in enumerate(STEPS[:11]):
            if key < 100:
                r.press(key, hold=75)
            frames = [(1, 7140), (0, 7140 if j < 8 else 14200)]
            for ch, f in frames:
                r.send(response("ICOM", f), ch, True)
            r.advance(r.time + 400)
    info = receiver(i, p)
    # CPU1 arming byte is absent from the first five releases.
    with (ROOT / "evidence" / "release-paths.csv").open() as f:
        entry = next(x for x in csv.DictReader(f) if x["name"] == info["build"])
    guard = int(entry["guard_ram"], 16) if entry["guard_ram"] else None
    info["cpu1_guard"] = entry["guard_ram"]
    info["cpu1_enqueue_offset"] = entry["call"]
    sel, op = (int(info[k], 16) for k in ["select_ram", "operate_ram"])

    # Follow the second CPU1 gate immediately after the arm test in the
    # three latest versions. Sample after each slice without altering code.
    if i in (2, 36, 8):
        a, _ = load(resolve(catalog()[i], [ROOT / "firmware"]))
        base = 0x2F14 if i == 2 else 0x2EE4

        def gp_offset(pc):
            return (
                m.c.u.reg_read(UC_MIPS_REG_GP) + struct.unpack_from("<h", a, pc)[0]
            ) & 65535

        gate = gp_offset(base)
        busy = gp_offset(base - 0x7C)
        store = {2: 0x7E30, 36: 0x7E14, 8: 0x7E08}[i]
        assert busy == gp_offset(store)
        assert struct.unpack_from("<II", a, store + 0xB0) == (0x0F4007C6, 0x24040014)
        info.update(busy_ram=hex(busy), delay_pc=hex(0x9D000000 + store + 0xB0))

        def busy_write(u, access, address, size, value, data):
            if "initial" not in row or "rf1" in row:
                return
            pc = u.reg_read(UC_MIPS_REG_PC) - 0x9D000000
            if pc == store and value:
                row.setdefault("busy_start", r.time - start)
            elif pc == store + 0x134 and not value and "busy_start" in row:
                row.setdefault("busy_end", r.time - start)

        m.c.u.hook_add(UC_HOOK_MEM_WRITE, busy_write, begin=busy, end=busy)
        timer = gp_offset(base + 0x50)
        info.update(gate_ram=hex(gate), timer_ram=hex(timer))

    def mask():
        return p.lines[1] >> 14 & 3

    def write(u, access, address, size, value, data):
        now = r.time - start
        call = hex(u.reg_read(UC_MIPS_REG_RA) - 8)
        level = value >> 14 & 3
        if call == info["call_pc"]:
            row.update(
                handler=now,
                port_pc=hex(u.reg_read(UC_MIPS_REG_PC)),
                written=level,
                select=p.c.ram[sel],
                operate=p.c.ram[op],
                bias_at_write=m.lines[5] >> 1 & 1,
            )
        if level == 3 and row.get("written") and "reassert" not in row:
            row.update(reassert=now, reassert_call=call)

    p.c.u.hook_add(UC_HOOK_MEM_WRITE, write, begin=PORTB, end=PORTB + 3)
    snap = Checkpoint(r)
    rows = []
    for case, side in [
        ("normal", 1),
        ("normal", 2),
        ("drop", 1),
        ("drop", 2),
        ("replay", 1),
        ("replay", 2),
        ("idle", 0),
        ("flip", 1),
        ("zero", 1),
        ("standby", 1),
        ("bypass", 1),
        ("early", 1),
        ("early", 2),
        ("late", 1),
        ("settled1", 1),
        ("settled1", 2),
        ("settled2", 1),
        ("settled2", 2),
        ("detectors", 1),
    ]:
        snap.restore()
        start = r.time
        row = dict(id=i, case=case, ptt=side)
        with r.cores(False):
            if case in ("standby", "bypass"):
                r.press(13, hold=75)
                r.advance(r.time + 500)
            if case.startswith("settled"):
                if case == "settled2":
                    r.press(1, hold=75)
                for _ in range(4):
                    for ch, f in frames:
                        r.send(response("ICOM", f), ch, True)
                    r.advance(r.time + 400)
            if case == "zero":
                p.adc[1] = 0
                r.advance(r.time + 200)
            start = r.time
            row.update(
                initial=mask(),
                initial_op=p.c.ram[op],
                initial_select=p.c.ram[sel],
                initial_rd7=m.lines[3] >> 7 & 1,
            )
            active = case in ("normal", "standby", "detectors") or case.startswith(
                "settled"
            )
            x22 = m.i2c.word(34)
            r.setptt(side)
            for ch, f in frames:
                r.send(response("ICOM", f), ch, True)
            duration = 1000 if case in ("normal", "drop", "late", "detectors") else 120
            at = 1 if case == "early" else 900 if case == "late" else 30
            prior = next(a for _, _, a, *_ in reversed(r.trace) if a >> 26 == 0x23)
            for tick in range(1, 2 * duration + 101):
                if case == "detectors" and tick == 41:
                    m.adc[:5] = [180, 8, 180, 8, 100]
                if tick == 2 * duration + 1:
                    if case == "detectors":
                        m.adc[:5] = [0] * 5
                    row["held"] = mask()
                    r.setptt(0)
                r.step()
                t = r.time - start
                if i in (2, 36, 8) and "rf1" not in row:
                    if x22 != m.i2c.word(34):
                        x22 = m.i2c.word(34)
                        row["x22"] = row.get("x22", "") + f"{t}:{x22:04x} "
                    if m.c.ram[gate]:
                        row.setdefault("gate_on", t)
                        row["gate_last"] = t
                    if m.c.ram[timer] == 17:
                        row.setdefault("timer17", t)
                if guard and m.c.ram[guard] == 1:
                    row.setdefault("armed", t)
                if m.spi and m.spi[0] >> 26 == 0x10 and m.spi[0] & 3:
                    row.setdefault("report", t)
                if m.lines[3] >> 7 & 1 != row["initial_rd7"]:
                    row.setdefault("rd7_change", t)
                if not m.lines[5] & 2:
                    row.setdefault("rf1", t)
                if mask() != row["initial"]:
                    row.setdefault("edge", t)
                    row.setdefault("first", mask())
                if not p.spi:
                    continue
                a = p.spi[0]
                if a >> 26 == 0x23:
                    prior = a
                # This is the receive slot after the wire transfer. In the
                # controls only, discard a natural release or replay one
                # observed word in an idle slot without changing guest code.
                if a >> 26 == 0x30:
                    assert a == RELEASE
                    row.setdefault("sent", t)
                    if not active:
                        p.spi[0] = 0
                elif (
                    a == 0
                    and at <= t < duration
                    and "injected" not in row
                    and case
                    in ("idle", "flip", "replay", "zero", "early", "bypass", "late")
                ):
                    if case == "flip" and "status" not in row:
                        p.spi[0] = prior | 1
                        row.update(status=t)
                    else:
                        row.update(injected=t)
                        p.spi[0] = RELEASE
            if "x22" in row:
                row["x22"] = row["x22"].strip()
            row.update(final=mask())
        validate(row)
        rows.append(row)
    return info, rows


def validate(r):
    case, i, side = r["case"], r["id"], r["ptt"]
    if "written" in r:
        assert r["operate"] and r["written"] == r["select"] + 1, r
        assert r["handler"] == r.get("injected", r.get("sent")), r
        assert r["edge"] == r["handler"] + 0.5, r
    if case in ("standby", "bypass"):
        assert not r["initial_op"] and r["held"] == 1 and "written" not in r, r
        if case == "bypass":
            assert "injected" in r, r
        return
    assert r["initial_op"] and r["initial"] == r["final"] == 3, r
    if case == "drop":
        assert "written" not in r and r["held"] == 3, r
    elif case == "idle":
        assert (
            r["written"] == 1 and r["held"] == 3 and r["reassert"] == r["handler"] + 0.5
        ), r
    elif case == "flip":
        assert r["written"] == r["held"] == 2, r
    elif case in ("early", "replay", "late", "zero"):
        assert r["written"] == r["held"] == side, r
        if case == "early":
            assert r["bias_at_write"] == 1, r
    elif i in (32, 33):
        assert "sent" not in r and r["held"] == 3 and "rf1" in r, r
    else:
        assert r["written"] == r["held"] == side and r["sent"] >= r["rf1"], r


def save(path, rows):
    with path.open("w", newline="") as f:
        w = csv.DictWriter(
            f,
            fieldnames=list(dict.fromkeys(k for row in rows for k in row)),
            lineterminator="\n",
        )
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--workers", type=int, default=6)
    args = parser.parse_args()
    args.folder.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(args.workers) as pool:
        data = list(pool.map(run, IDS))
    save(args.folder / "receiver.csv", [info for info, _ in data])
    save(args.folder / "trials.csv", [r for _, rows in data for r in rows])

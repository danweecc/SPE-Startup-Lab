"""Offline stock CPU2 formatter vs replacement paired UART captures."""

from unified import Unified, new_workspace, transaction, SIM
from settings_store import update
from pc_level import (
    CPU,
    BASE,
    UC_MIPS_REG_A0,
    UC_MIPS_REG_A1,
    UC_MIPS_REG_PC,
    dis,
    jobs,
    Path,
    sys,
    csv,
)
from concurrent.futures import ProcessPoolExecutor
from tempfile import TemporaryDirectory
import re


def stock(c, side, old, levels):
    d = dis(c)
    cpu = CPU(c, d)
    u = cpu.u
    gp = 65536 + int(d[0x102C].split()[-1], 0)

    def adr(k):
        return gp + int(d[k].split()[-1].split("(")[0], 0)

    start = [
        k - 4
        for k, s in d.items()
        if s.endswith("zero, 0x50") and d.get(k + 4, "").endswith("zero, 0x43")
    ][side]
    enabled, active, level, flag, saved = [
        adr(k) for k in range(start, start + 192, 4) if d[k].startswith("lbu ")
    ]
    end = next(k for k in range(start, start + 300, 4) if d[k].startswith("j "))
    dest = int(d[end].split()[-1], 0) & 0x7FFFF

    def replay(on, value):
        for a, v in [(enabled, on), (active, side), (level, value)]:
            cpu.put(a, v, 1)
        u.emu_start(BASE + start, BASE + dest, count=120)
        assert u.reg_read(UC_MIPS_REG_PC) == BASE + dest
        return bytes(
            u.mem_read(u.reg_read(UC_MIPS_REG_A0) & 65535, u.reg_read(UC_MIPS_REG_A1))
        ).decode()

    result = [replay(0, 0)]
    # Simulate the saved result of the original query, not its UART parser.
    cpu.put(saved, old, 1)
    for level_value in levels:
        result.append(replay(1, level_value))
    result.append(replay(0, 0))
    assert replay(0, 0) == "PC;"
    return result


def trial(job):
    i, name, b, c = job
    rows = []
    with TemporaryDirectory() as td:
        p = Path(td) / "radio"
        new_workspace(p, i)
        req = dict(radio="FLEX-RADIO", baud=9600)
        transaction(p, dict(cat1=req, cat2=req))

        def seed(i, n, data):
            data = bytearray(data)
            for side in range(2):
                start = 0x8200 + (33 if name.endswith("pk1") else 36) * side + 12
                data[start : start + 3] = bytes(
                    [11 + side, 32 + side, (46 if i == 9 else 56) + side]
                )
            return bytes(data), []

        update(p, seed)
        original = transaction(p)[2]
        for side in range(2):
            r = Unified(p, True)
            r.p.dispatch.baud = [9600, 9600]
            r.frequency(14050)
            r.put(153, 1)

            def press(k, t=55):
                r.put(111, k)
                r.advance(t)

            r.advance(180)
            if side:
                press(1, 170)
            ch = 1 - side
            tx = r.p.tx[ch]

            def commands():
                return [s.decode() for s in re.findall(rb"PC[0-9]*;", bytes(tx))]

            if "PC;" not in commands():
                r.advance(265)
            assert "PC;" in commands(), (
                i,
                side,
                r.mode,
                bytes(tx),
                hex(r.get(39 + side)),
            )
            old = 73 + side
            r.p.dispatch.incoming[ch].extend(f"PC{old:03d};".encode())
            r.advance(24)
            tx.clear()
            levels = []
            for key in [13, 11] if i == 25 else [13, 11, 11]:
                press(key)
                assert r.mode == "OPERATE", (i, side, r.mode)
                index = r.get(118)
                levels.append(
                    (20, 40, 60)[index]
                    if i == 24
                    else (11 + side, 32 + side, (46 if i == 9 else 56) + side)[index]
                )
            press(13)
            assert r.mode == "STANDBY"
            observed = ["PC;"] + [s for s in commands() if s != "PC;"]
            expected = stock(c, side, old, levels)
            assert observed == expected, (
                i,
                side,
                observed,
                expected,
                r.get(154),
                r.info()["frequency"],
            )
            assert not r.info()["PA"] and transaction(p)[2] == original
            rows.append(
                [i, name, side + 1, " ".join(expected), " ".join(observed), "PASS"]
            )
    return rows


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f)
        w.writerow("id build input stock_formatter replacement_uart result".split())
        for rows in pool.map(trial, jobs(Path(sys.argv[1]))):
            w.writerows(rows)
            f.flush()

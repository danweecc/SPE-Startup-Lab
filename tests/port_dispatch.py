"""Offline parser survey. Stop at event insertion, never run the command handler."""

import sys, csv
from pathlib import Path
from fidelity_run import stock_catalog, resolve, load
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_HOOK_CODE
from unicorn.mips_const import (
    UC_MIPS_REG_GP,
    UC_MIPS_REG_SP,
    UC_MIPS_REG_A0,
    UC_MIPS_REG_PC,
)

BASE = 0x9D000000


def replay(x, pc, uart, messages):
    c = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32)
    c.mem_map(0x1D000000, 0x80000)
    c.mem_write(0x1D000000, bytes(x))
    c.mem_map(0, 65536)
    c.mem_map(0x1F800000, 0x100000)
    c.reg_write(UC_MIPS_REG_GP, 0xA0008170)
    c.reg_write(UC_MIPS_REG_SP, 0xA000F000)
    state = c.context_save()
    off = 0x1F806000 + uart * 256
    c.mem_write(off + 16, bytes([1]))
    entry = pc - 24 if x[pc - 24 : pc - 22] == bytes.fromhex("80bf") else pc - 20
    read = BASE + entry + 4
    event = BASE + 0x1818

    def feed(c, *_):
        if not data:
            c.emu_stop()
        else:
            c.mem_write(off + 48, bytes([data.pop(0)]))

    def stop(c, *_):
        out.append(c.reg_read(UC_MIPS_REG_A0))
        c.emu_stop()

    c.hook_add(UC_HOOK_CODE, feed, begin=read, end=read)
    c.hook_add(UC_HOOK_CODE, stop, begin=event, end=event)
    results = []
    for msg in messages:
        data = list(msg)
        out = []
        c.context_restore(state)
        c.mem_write(0, bytes(65536))
        c.emu_start(BASE + entry, BASE + len(x), count=8000)
        assert not data and c.reg_read(UC_MIPS_REG_PC) in (read, event), (
            hex(pc),
            msg,
            out,
        )
        results.append(out[0] if out else None)
    return results


def scan(row, record, root):
    assert row["name"] == record["name"]
    x = load(resolve(row, [root]))[0]
    a, b = [int(record[k], 16) for k in ("U1RX", "U2RX")]
    j = a + 168
    assert (
        x[j : j + 4] == bytes.fromhex("01040424")
        and ((int.from_bytes(x[j + 28 : j + 32], "little") * 4) & 0xFFFFF) == 0x1818
    )
    ant = replay(
        x,
        a,
        0,
        [
            b"FA;",
            b"IF;",
            b"FA00014250000;",
            b"ID;",
            b"IF00014250000;",
            b"UUUUU\1\x80\x80",
        ],
    )
    cmds = replay(x, b, 2, [b"UUUUU" + bytes([1, k, k]) for k in range(256)])
    # Immediate constants are evidence of dispatcher shape only. Optimized
    # adjacent cases may be reached by inequalities without a literal match.
    matches = [
        j
        for j in range(0x8000, len(x) - 4, 4)
        if 0x80 <= x[j] <= 0x99 and x[j + 1] == 2 and x[j + 3] == 36 and x[j + 2] < 32
    ]
    assert matches and matches[-1] - matches[0] < 1024
    return [
        row["name"],
        *ant,
        sum(k is not None for k in cmds[:128]),
        sum(v == 0x200 + k for k, v in enumerate(cmds) if k >= 128),
        hex(matches[0]),
        " ".join(f"{i:02X}" for i in sorted(x[j] for j in matches)),
    ]


if __name__ == "__main__":
    with open(sys.argv[2]) as inp, open(sys.argv[3], "w", newline="") as output:
        w = csv.writer(output, lineterminator="\n")
        w.writerow(
            [
                "name",
                "FA",
                "IF",
                "FA_set",
                "ID",
                "IF_set",
                "lcd",
                "keys",
                "upper_200_plus",
                "first_literal",
                "dispatcher_literals_hex",
            ]
        )
        for row, record in zip(stock_catalog(), csv.DictReader(inp), strict=True):
            w.writerow(scan(row, record, Path(sys.argv[1])))

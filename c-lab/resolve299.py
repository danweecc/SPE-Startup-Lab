"""Bounded address replay of original MIPS slices. No peripheral writes."""

import csv, sys, re
from pathlib import Path
from unified import SPANS
from access37 import jobs, drivers, dis, BASE
from matrix import CPU
from unicorn.mips_const import UC_MIPS_REG_0 as Z, UC_MIPS_REG_PC as PC
from state_backup import address
from service import spans


def resolve(job, rows):
    i, name, b, c = job
    d = dis(b)
    w = next(k for k, v in drivers(b).items() if v == "W")
    cpu = CPU(b, d)
    u = cpu.u

    def reg(j, v):
        u.reg_write(Z + j, v)

    def run(start):
        u.emu_start(BASE + start, BASE + w, count=100)
        assert u.reg_read(PC) == BASE + w, (i, hex(start), hex(u.reg_read(PC)))
        return u.reg_read(Z + 4)

    def before(k, predicate):
        return next(j for j in range(k - 4, k - 300, -4) if predicate(d[j]))

    slots = sorted({x[4] for x in SPANS[i]})
    keys = [int(r["offset"], 16) for r in rows if r["build"] == name]
    pair = next(k for k in keys if k + 36 in keys and d[k + 36 - 4].endswith("0xc3"))
    last = next(x for x in keys if x > pair + 36)
    for k in keys:
        assert d[k].startswith("jal ") and int(d[k].split()[-1], 0) & 0x7FFFF == w
        loc = set()
        method = "MIPS"
        if k in (pair, pair + 36, last):
            start = (
                before(last if k == last else pair, lambda s: s.startswith("jal ")) + 8
            )
            off = 0 if k == last else 1 if k == pair else 2
            label = ["ATU L", "ATU C", "ATU side and high bits"][off]
            for slot in slots:
                u.mem_write(0x4000, slot.to_bytes(2, "little") * 64)
                for bank in range(2):
                    for ant in range(1, 7):
                        reg(16, 0xA0004000)
                        reg(17, bank)
                        reg(18, bank)
                        reg(2, ant)
                        v = run(start)
                        if off == 2:
                            v = run(pair + 8)
                        assert v == address(bank, ant, slot) + off, (
                            i,
                            hex(k),
                            slot,
                            bank,
                            ant,
                            hex(v),
                        )
                        loc.add(v)
        elif i == 27 and k < 0x6B78 or i == 9 and k >= 0x141BC:
            label = "maintenance loop"
            start = 0x69DC if i == 27 else 0x141B4
            reg(16, 0)
            for _ in range(190):
                v = run(start)
                call = u.reg_read(Z + 31) - BASE - 8
                if call == k:
                    loc.add(v)
                start = call + 8
                if start in (0x6B68, 0x141E4) and len(loc) == (10 if i == 27 else 11):
                    break
            assert len(loc) == (10 if i == 27 else 11)
        elif k < pair:
            label = "identity"
            assert d[k - 12].endswith("$zero, 0x9c") and d[k - 28].endswith(
                "$zero, 0x9c"
            )
            for value in (0, 1):
                reg(6, value)
                reg(2, 0)
                reg(7, 1)
                reg(3, 1)
                loc.add(run(k - 28))
            assert loc == {156}
        else:
            seq = [d[t] for t in range(k - 128, k, 4)]
            bases = [
                int(x.split()[-1], 0)
                for x in seq
                if re.match(r"(ori|addiu) \$\w+, \$zero, 0x(80..|30)$", x)
            ]
            assert len(bases) in (1, 3), (i, hex(k), bases)
            base = min(bases)
            label = {
                0x30: "standby gain",
                0x805F: "P0",
                0x8080: "RF",
                0x807D: "RF",
                0x80A6: "extra band trim",
                0x80A3: "level trim",
            }[base]
            indexed = base != 0x80A3
            start = next(
                j
                for j in range(k - 128, k, 4)
                if d[j].startswith("sw ")
                and d[j].endswith("0x10($sp)")
                and j
                > max(
                    t
                    for t in range(k - 128, k, 4)
                    if d[t].endswith(", " + hex(bases[-1]))
                )
            )
            source = int.from_bytes(b[start : start + 4], "little") >> 16 & 31
            for a in bases:
                for n in range(256 if indexed else 1):
                    for j in range(1, 29):
                        reg(j, 0)
                    reg(source, a)
                    u.mem_write(0, bytes([n]) * 64)
                    v = run(start)
                    assert v == a + n, (i, hex(k), hex(a), n, hex(v))
                    loc.add(v)
            method = (
                "MIPS after base selection, all byte indices"
                if indexed
                else "MIPS after level selection"
            )
        assert loc and not any(0xC000 <= x <= 0xE8FF for x in loc)
        yield [
            i,
            name,
            hex(k),
            label,
            method,
            len(loc),
            hex(min(loc)),
            hex(max(loc)),
            spans(loc) if len(loc) < 600 else "see ATU formula",
        ]


if __name__ == "__main__":
    rows = list(csv.DictReader(open(sys.argv[2])))
    with open(sys.argv[3], "w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow("id build offset role method distinct low high ranges".split())
        for job in jobs(Path(sys.argv[1])):
            for row in resolve(job, rows):
                wr.writerow(row)
    assert len(rows) == 299
    with open(sys.argv[3]) as f:
        out = list(csv.DictReader(f))
    assert len(out) == 299 and {(r["build"], r["offset"]) for r in out} == {
        (r["build"], r["offset"]) for r in rows
    }

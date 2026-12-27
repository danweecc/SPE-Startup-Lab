"""Original CPU2 receive and restore replay, starting at the ISR's byte handler."""

from pc_level import (
    CPU,
    BASE,
    dis,
    jobs,
    Path,
    sys,
    csv,
    UC_MIPS_REG_A0 as A0,
    UC_MIPS_REG_A1 as A1,
    UC_MIPS_REG_PC as PC,
)
from unicorn.mips_const import UC_MIPS_REG_RA as RA


def trace(job, side):
    i, name, b, c = job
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
    loads = [k for k in range(start, start + 192, 4) if d[k].startswith("lbu ")]
    enabled, active, level, flag, saved = map(adr, loads)
    end = next(k for k in range(start, start + 300, 4) if d[k].startswith("j "))
    dest = int(d[end].split()[-1], 0) & 0x7FFFF
    (entry,) = [
        k for k, s in d.items() if s.startswith("lw ") and s.endswith("0x44($a1)")
    ]
    calls = sorted(k for k, s in d.items() if s == f"jal 0x{0xD000000 + entry:x}")
    call = calls[side]
    buf = int(d[call + 4].split()[-1], 0)
    stores = [
        k
        for k, s in d.items()
        if s.startswith("sb ") and s.endswith(d[loads[-1]].split()[-1])
    ]

    def tx(on, value=31, sel=side):
        for a, v in [(enabled, on), (active, sel), (level, value)]:
            cpu.put(a, v, 1)
        u.emu_start(BASE + start, BASE + dest, count=120)
        assert u.reg_read(PC) == BASE + dest
        return bytes(u.mem_read(u.reg_read(A0) & 65535, u.reg_read(A1))).decode()

    def rx(code, frame=b"PC073;", expire=False):
        for k in range(3):
            cpu.put(buf + 0x44 + 4 * k, 0xA0006000 + 4 * k)
        cpu.put(0x6004, code)
        for j, v in enumerate(frame):
            if expire and j == 3:
                cpu.put(0x6000, 0)
            u.reg_write(A0, v)
            u.reg_write(A1, 0xA0000000 + buf)
            u.reg_write(RA, BASE + 0x3FFFC)
            u.emu_start(BASE + entry, BASE + 0x3FFFC, count=1000)
            assert u.reg_read(PC) == BASE + 0x3FFFC
        return cpu.get(saved) & 255

    def clear():
        u.mem_write(0, bytes(65536))

    codes = []
    for code in [0x4FF, 0x5FF, 0x1FF, 0x20C, 0x20D]:
        clear()
        assert tx(0) == "PC;"
        if rx(code) == 73:
            codes.append(code)
    assert len(codes) == 1, (i, side, codes, stores)
    code = codes[0]
    clear()
    unsol = rx(code)
    q = tx(0)
    got = rx(code)
    repeat = rx(code, b"PC082;")
    set1 = tx(1)
    during = rx(code, b"PC024;")
    set2 = tx(1, 45)
    restored = tx(0)
    again = tx(0)
    clear()
    tx(0)
    tx(1)
    missing = tx(0)
    clear()
    tx(0)
    rx(code)
    tx(1)
    switched = tx(1, 31, 1 - side)
    clear()
    tx(0)
    late = rx(code, expire=True)
    clear()
    tx(0)
    short = rx(code, b"PC12;")
    clear()
    tx(0)
    invalid = rx(code, b"PC1A2;")
    clear()
    tx(0)
    high = rx(code, b"PC150;")
    clear()
    tx(0)
    rx(code)
    tx(1)
    tx(0)
    unarmed = rx(code, b"PC049;")
    tx(0)
    tx(1)
    stale = tx(0)
    for original in range(101):
        frame = f"PC{original:03d};"
        assert tx(0) == "PC;"
        assert rx(code, frame.encode()) == original
        assert tx(1, 27) == "PC027;"
        assert tx(0) == frame
    assert (got, repeat, during, restored, again, missing, switched, stale) == (
        73,
        82,
        82,
        "PC082;",
        "PC;",
        "PC000;",
        "PC073;",
        "PC073;",
    )
    return [
        i,
        name,
        side + 1,
        hex(entry),
        hex(call),
        hex(buf),
        hex(code),
        hex(start),
        " ".join(map(hex, stores)),
        hex(saved),
        unsol,
        q,
        got,
        repeat,
        set1,
        during,
        set2,
        restored,
        again,
        missing,
        switched,
        late,
        short,
        invalid,
        high,
        unarmed,
        stale,
        101,
    ]


if __name__ == "__main__":
    with open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            "id build input parser uart_call context config formatter stores saved unsolicited query got repeat set1 during set2 restore again missing switched expired short nondigit high after_restore no_new_answer restored_values".split()
        )
        for job in jobs(Path(sys.argv[1])):
            for s in range(2):
                w.writerow(trace(job, s))
                f.flush()

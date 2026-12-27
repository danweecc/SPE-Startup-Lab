"""Replay CPU2 CAT formatter up to, but excluding, its UART enqueue."""

from access37 import jobs, dis, Path, sys, csv, BASE
from matrix import CPU
from unicorn.mips_const import UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_PC


def run(job):
    i, name, b, c = job
    d = dis(c)
    gp = 65536 + int(d[0x102C].split()[-1], 0)

    def adr(k):
        return gp + int(d[k].split()[-1].split("(")[0], 0)

    starts = [
        k - 4
        for k, s in d.items()
        if s.endswith("zero, 0x50") and d.get(k + 4, "").endswith("zero, 0x43")
    ]
    assert len(starts) == 2
    cpu = CPU(c, d)
    u = cpu.u
    for side, start in enumerate(starts):
        enabled, active, level = [
            adr(k) for k in range(start, start + 56, 4) if d[k].startswith("lbu ")
        ]
        store = [
            k
            for k, s in d.items()
            if k < start
            and s.startswith("sb ")
            and s.endswith(d[start + (48 if side else 44)].split()[-1])
        ]
        end = next(k for k in range(start, start + 300, 4) if d[k].startswith("j "))
        dest = int(d[end].split()[-1], 0) & 0x7FFFF

        def replay(on, sel, n):
            u.mem_write(0, bytes(4096))
            for a, v in [(enabled, on), (active, sel), (level, n)]:
                cpu.put(a, v, 1)
            u.emu_start(BASE + start, BASE + dest, count=120)
            assert u.reg_read(UC_MIPS_REG_PC) == BASE + dest
            return bytes(
                u.mem_read(
                    u.reg_read(UC_MIPS_REG_A0) & 65535, u.reg_read(UC_MIPS_REG_A1)
                )
            ).decode()

        for v in range(101):
            assert replay(1, side, v) == f"PC{v:03d};", (i, side, v, replay(1, side, v))
        yield [
            i,
            name,
            side + 1,
            hex(start),
            hex(level),
            " ".join(map(hex, store)),
            replay(1, side, 42),
            replay(0, side, 42),
            replay(1, 1 - side, 42),
        ]


if __name__ == "__main__":
    with open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            "id build input formatter value_ram stores active disabled inactive".split()
        )
        for j in jobs(Path(sys.argv[1])):
            w.writerows(run(j))

"""Trace simulated CPU1 at GPIO, tuner recall and expander writes."""

from bias_probe import *
from lab import BASE, PC
from unicorn.mips_const import UC_MIPS_REG_RA, UC_MIPS_REG_SP


def trace(args):
    j, d = args
    r = rig(j)
    i, name, *_ = j
    m = r.m
    q = counter_setup(r, i)
    r.advance(2200)
    if any("CAT NONE" in line for line in m.screen()):
        r.advance(9000)
    if any("Standby" in line for line in m.screen()):
        key(r, 13)
    r.advance(r.time + 500)
    r.setptt(1)
    r.advance(r.time + 160)
    q.forward = q.drive = True
    m.adc[0] = m.adc[2] = 250
    q.khz = 14060
    r.advance(r.time + 750 + d)
    t = r.time
    log = []

    def event(tag, value):
        sp = m.u.reg_read(UC_MIPS_REG_SP) & 65535
        data = m.u.mem_read(sp, min(192, 65536 - sp))
        stack = [
            hex(x - BASE)
            for k in range(0, len(data), 4)
            if BASE < (x := int.from_bytes(data[k : k + 4], "little")) < BASE + 0x40000
        ]
        log.append(
            [
                r.time - t,
                tag,
                value,
                hex(m.u.reg_read(PC) - BASE),
                hex(m.u.reg_read(UC_MIPS_REG_RA) - BASE),
                stack,
            ]
        )

    class Pins(dict):
        def __setitem__(self, k, v):
            mask = {0: 128, 5: 2, 3: 64}.get(k, 0)
            if (v ^ self.get(k, 0)) & mask:
                event("ADF"[{0: 0, 3: 1, 5: 2}[k]], v & mask)
            super().__setitem__(k, v)

    m.lines = Pins(m.lines)
    old = m.i2c.write

    def write(time, x):
        if len(x) >= 3 and x[0] >> 1 in (32, 33, 34):
            event("exp", list(x))
        old(time, x)

    m.i2c.write = write

    class Watch(bytearray):
        def __getitem__(self, k):
            if type(k) == int and k >= 65536:
                event("EE", hex(k))
            return super().__getitem__(k)

    m.ee = Watch(m.ee)
    q.khz = 7140
    if i == 16:
        from unicorn.mips_const import UC_MIPS_REG_GP

        gp = m.u.reg_read(UC_MIPS_REG_GP) & 65535
        prev = None
        while r.time < t + 250:
            r.step()
            buf = m.u.mem_read(gp - 0x7F6C, 32)
            head, tail = buf[:2]
            if head >= 64 or tail >= 64:
                raise ValueError((head, tail))
            queue = [
                int.from_bytes(m.u.mem_read(0x508 + j * 2, 2), "little")
                for j in [(head + k) % 64 for k in range((tail - head) % 64)]
            ]
            cur = (head, tail, queue)
            if (
                cur != prev
                or buf[28] in [160, 150, 140, 10, 1]
                or (r.time - t) % 10 == 0
            ):
                event(
                    "queue",
                    [
                        head,
                        tail,
                        queue,
                        buf[28],
                        m.writes,
                        int.from_bytes(
                            m.u.mem_read(0x508 + ((head - 1) % 64) * 2, 2), "little"
                        ),
                    ],
                )
            prev = cur
    r.advance(t + 420)
    return dict(id=i, name=name, d=d, events=log)


if __name__ == "__main__":
    builds = list(jobs(Path(sys.argv[1])))
    with ProcessPoolExecutor(5) as pool, open(sys.argv[2], "w") as f:
        for row in pool.map(
            trace, [(builds[i], d) for i in (16, 7, 17, 18, 19, 1) for d in (0, 16)]
        ):
            print(json.dumps(row), file=f, flush=True)

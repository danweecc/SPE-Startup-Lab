"""Offline original EEPROM driver census and paired trace. No actual device."""

import csv, sys, json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from storage_audit import entries, dis, Path, jobs, BASE, A, RA, UC_HOOK_CODE
from rx28 import configured


def drivers(b):
    d = dis(b)
    f = list(entries(d))
    assert len(f) in (2, 3)
    return dict(zip(f, ["W", "F", "R"] if len(f) == 3 else ["W", "R"]))


def trace(task):
    job, mode = task
    i, name, b, c = job
    funcs = drivers(b)
    r = configured(job, True, False)
    m = r.m
    log = Counter()
    if mode in ("service", "clear", "bulk"):
        m.ee[0xAD] = m.ee[0xB0] = m.ee[0xB1] = 1
        m.ee[3] = 17
        m.ee[0x805E] = 99
    if mode == "fault":
        r.p.adc[1] = 500
    if mode == "shutdown":
        r.p.port[6] = r.p.port.get(6, 0) | 32768
    if mode == "hidden":
        m.ee[0xB1] = 255
    phase = mode + "-boot"

    def hook(u, pc, size, data):
        a = u.reg_read(A) & 0x3FFFF
        ret = (u.reg_read(RA) - 8) & 0x7FFFF
        log[phase, funcs[pc - BASE], ret, a] += 1

    for k in funcs:
        m.u.hook_add(UC_HOOK_CODE, hook, begin=BASE + k, end=BASE + k)
    m.u.ctl_flush_tb()
    r.advance(1950)
    if any("CAT NONE" in s for s in m.screen()):
        r.advance(9000)
    screens = {}
    if mode in ("shutdown", "hidden", "lcd"):
        phase = mode

        def tap(k):
            r.press(k)
            r.advance(r.time + 550)

        if mode == "shutdown":
            tap(11)
            tap(4)
            tap(1)
            phase = "local-off"
            tap(10)
            r.advance(r.time + 1700)
        elif mode == "hidden":
            tap(13)
            r.press_contacts([8, 12], 1180)
            r.advance(r.time + 1450)
            screens["entry"] = " ".join(m.screen())
            if "WARRANTY" in screens["entry"]:
                for key in (16, 17, 16, 17):
                    tap(key)
        else:
            for key in [17] + [16] * (3 if i in (9, 11, 24) else 4) + [17]:
                tap(key)
            screens["entry"] = " ".join(m.screen())
            if "CONTRAST" in screens["entry"]:
                tap(6)
                tap(8)
                r.press_contacts([13], 1250)
                r.advance(r.time + 1750)
        screens[mode] = " ".join(m.screen())
    elif mode in ("clear", "bulk"):
        phase = mode + "-menu"
        r.press(17)
        r.advance(r.time + 350)
        for _ in range(7 if i in (9, 11, 24) else 8):
            r.press(16)
            r.advance(r.time + 350)
        r.press(17)
        r.advance(r.time + 360)
        screens["entry"] = " ".join(m.screen())
        if "LOG" in screens["entry"]:
            phase = mode
            r.press_contacts([4, 10] if mode == "bulk" else [9, 13], 1250)
            r.advance(r.time + 3900)
        screens[mode] = " ".join(m.screen())
    elif mode == "fault":
        phase = mode
        r.press(13)
        r.advance(r.time + 550)
        r.setptt(1)
        r.advance(r.time + 2650)
        r.board.faults.add("Drive trip")
        r.advance(r.time + 4450)
        screens[mode] = " ".join(m.screen())[:190]
    elif mode != "normal":
        phase = mode
        r.press_contacts([1 if mode == "reset" else 4, 10], 1250)
        r.advance(r.time + (4200 if mode == "reset" else 2900))
        screens[mode] = " ".join(m.screen())[:190]
    for phase, key in (
        []
        if mode != "normal"
        else [
            ("ant", 4),
            ("power", 11),
            ("input", 1),
            ("input2", 1),
            ("cat", 14),
            ("display", 12),
            ("set", 17),
            ("close", 12),
            ("off", 10),
        ]
    ):
        r.press(key)
        r.advance(r.release + 230)
        screens[phase] = " ".join(x.strip(" ~") for x in m.screen()[:3]).strip()[:65]
    return dict(
        mode=mode,
        id=i,
        name=name,
        access=[list(k) + [v] for k, v in log.items()],
        bus=dict(m.eeops),
        peer=dict(r.p.eeops),
        screens=screens,
    )


if __name__ == "__main__":
    with ProcessPoolExecutor(6) as pool, open(sys.argv[2], "w") as out:
        for x in pool.map(
            trace,
            [
                (j, s)
                for j in jobs(Path(sys.argv[1]))
                for s in (
                    sys.argv[3:]
                    or (
                        "normal",
                        "reset",
                        "log",
                        "service",
                        "fault",
                        "bulk",
                        "clear",
                        "lcd",
                        "shutdown",
                        "hidden",
                    )
                )
            ],
        ):
            print(json.dumps(x), file=out, flush=True)

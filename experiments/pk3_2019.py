"""Offline side-by-side 2019 1.5K-FA comparison. No physical transport."""
import csv
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "simulator"))
from core_matrix import jobs
from rx28 import configured
from history_boot import boot
from history_map import compare
from flash import digest
from calibration import profiles
from observer import profile


def pulse(args):
    job, identity, fault, duration, combiner = args
    i, name, main, _ = job
    r = configured(job, cat=True, tuner=True, identity=identity)
    m = r.m
    m.ee[0xB2] = combiner
    cfg = profile(digest(main))
    m.adc[5] = 75
    r.p.adc[1:3] = [500, 0]
    with r.cores(False):
        r.advance(3000)
        assert "Standby" in "".join(m.screen()), m.screen()
        r.press(13)
        r.advance(3850)
        r.setptt(1)
        r.advance(4300)
        assert m.c.get(m.rf["tx"]) & 255 and m.c.get(m.rf["op"]) & 255
        assert not m.lines.get(5, 0) & 2
        r.board.faults.add(fault)
        first = {}
        for t in range(1, 1501):
            r.advance(4300 + t)
            if t == duration:
                r.board.faults.clear()
            if m.lines.get(5, 0) & 2:
                first.setdefault("rf1", t)
            if not m.c.get(m.rf["op"]) & 255:
                first.setdefault("standby", t)
            if m.c.get(cfg["fault"]) & 3:
                first.setdefault("flag", t)
        lcd = " ".join(" ".join(m.screen()).split())
    return dict(build=name, identity=identity, combiner=combiner, stimulus=fault, pulse_ms=duration,
                fault_ms=first.get("flag"), inhibit_ms=first.get("rf1"),
                standby_ms=first.get("standby"), lcd=lcd)


def civ(job):
    rows = []
    saved = None
    for cycle in (0, 1):
        r = configured(job, cat=True, tuner=True, identity=25)
        if saved is not None:
            r.m.ee[:] = saved
        with r.cores(False):
            r.advance(3000)
            if cycle and (r.m.c.get(r.m.rf["input"]) & 1):
                r.press(1)
                r.advance(r.time + 500)
            sequence = [(1,"00",7100), (1,"1c03",14200), (1,"00",21200),
                        (1,"03",28500), (1,"1c03",7100), (2,"00",14200),
                        (2,"1c03",28500)]
            for port, cmd, khz in (sequence if not cycle else [(1,"00",14100)]):
                if port==2 and cmd=="00":
                    r.press(1)
                    r.advance(r.time + 500)
                payload = bytes.fromhex(f"{khz * 1000:010d}")[::-1]
                r.send(bytes.fromhex("fefe00a4"+cmd)+payload+bytes([253]), 2-port, True)
                r.advance(r.time + 500)
                assert r.m.c.get(r.m.rf["input"]) & 1 == port-1
                rows.append(dict(build=job[1], cycle=cycle, port=port, command=cmd,
                                 sent_khz=khz, cache_khz=r.m.c.get(r.m.rf["freq"][port-1]),
                                 cpu2_flag=r.p.u.mem_read(0x1dd,1)[0] if job[0]==20 else "",
                                 lcd=r.m.screen()[-1].strip()))
            saved = bytes(r.m.ee)
    return rows


def antenna(job):
    """Run the February antenna qualifier up to the queue call, without I/O."""
    from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32
    from unicorn.mips_const import UC_MIPS_REG_GP, UC_MIPS_REG_PC
    cpu = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32)
    cpu.mem_map(0, 65536)
    cpu.mem_map(0x1d000000, 0x80000)
    cpu.mem_write(0x1d000000, job[2])
    cpu.reg_write(UC_MIPS_REG_GP, 0xa0008170)
    base = 0x9d000000
    # Stop at the queue target after executing the actual branch delay slot.
    from unicorn import UC_HOOK_CODE
    cpu.hook_add(UC_HOOK_CODE, lambda c,*args: c.emu_stop(),
                 begin=base+0x1818, end=base+0x1818)
    cpu.hook_add(UC_HOOK_CODE, lambda c,*args: c.emu_stop(),
                 begin=base+0x3210, end=base+0x3210)
    results = []
    for identity in (13, 15, 23, 25):
        limit = 350 if identity in (13,23) else 500
        for ratio, bypass in ((limit,0), (limit+1,0), (limit+1,1)):
            cpu.mem_write(0, bytes(0x6000))
            cpu.mem_write(0x1a3, bytes([identity,bypass]))
            cpu.mem_write(0x376, bytes([1]))
            cpu.mem_write(0x459, bytes([18]))
            cpu.mem_write(0x30e, ratio.to_bytes(2,"little"))
            first = None
            for tick in range(1, 503):
                cpu.emu_start(base+0x30dc, base+0x60000, count=180)
                assert cpu.reg_read(UC_MIPS_REG_PC) in (base+0x3210,base+0x1818)
                if cpu.mem_read(0x398,1)[0]&8:
                    first = tick
                    break
            assert first == (501 if ratio>limit and not bypass else None)
            results.append(dict(selector=identity,swr_x100=ratio,bypass=bypass,first_tick=first))
    return results


def run(folder):
    files = [next(jobs(folder / f)) for f in ("13_02_19_B.pk3", "29_07_19_A.pk3")]
    with ProcessPoolExecutor(6) as pool:
        tasks = [(j, identity, fault, ms, c) for c in (0,1) for j in files for identity in (15,25)
                 for fault, durations in [("Drive trip", (150, 350, 1500)),
                                          ("SWR trip", (75, 1500))]
                 for ms in durations]
        rows = list(pool.map(pulse, tasks))
        boots = list(pool.map(boot, files))
        frames = sum(pool.map(civ, files), [])
    assert [r["cache_khz"] for r in frames] == [
        7100,7100,21200,28500,28500,14200,14200,14100,
        7100,14200,14200,14200,7100,0,28500,14100]
    for r in rows:
        feb = r["build"].startswith("13_")
        if r["stimulus"] == "Drive trip":
            flag = inhibit = standby = 501 if feb else 201 if r["combiner"] else 81
        else:
            flag, inhibit, standby = (101,101,101) if feb else (51,70,69)
        expected = (flag,inhibit,standby) if r["pulse_ms"] >= flag else (None,)*3
        assert (r["fault_ms"],r["inhibit_ms"],r["standby_ms"]) == expected, r
    with (ROOT / "evidence/pk3-2019-civ.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, frames[0], lineterminator="\n")
        w.writeheader()
        w.writerows(frames)
    with (ROOT / "evidence/pk3-2019-pulses.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    report = []
    for job, trials in zip(files, boots):
        row, _ = compare(job)
        row["identity_trials"] = {str(t[5]): t[6] for t in trials}
        row["calibration_fields"] = len(profiles()[digest(job[2])]["t"]["rows"])
        report.append(row)
    fields = ("field", "ee", "fallback")
    calibration = [[tuple(r[key] for key in fields) for r in profiles()[digest(job[2])]["t"]["rows"]]
                   for job in files]
    assert calibration[0] == calibration[1] and len(calibration[0]) == 73
    report[0]["antenna_qualifier"] = antenna(files[0])
    (ROOT / "evidence/pk3-2019.json").write_text(json.dumps(report, indent=2)+"\n")
    print(len(rows), "pulse trials,", sum(map(len, boots)), "identity trials")


if __name__ == "__main__":
    run(Path(sys.argv[1]).resolve())

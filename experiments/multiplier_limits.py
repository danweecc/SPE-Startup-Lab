"""Replay stock sustained-power comparisons. Virtual CPU only."""

import csv
import sys
from hashlib import sha256
from pathlib import Path

from unicorn import UC_ARCH_MIPS, UC_HOOK_CODE, UC_MODE_MIPS32, Uc
from unicorn.mips_const import (
    UC_MIPS_REG_GP,
    UC_MIPS_REG_PC,
    UC_MIPS_REG_RA,
    UC_MIPS_REG_SP,
    UC_MIPS_REG_V0,
)

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"simulator"))
from core_matrix import jobs
from fw import dis
from lab import BASE
from power_pickoff import curves
from rf_layout import layout


def imm(v):
    return int(v.split()[-1].split("(")[0], 0)


def assess(job, *, levels=False, gaps=False):
    i, n, b, _ = job
    d = dis(b)
    cfg = layout(sha256(b).hexdigest())
    gp = 65536 + imm(d[0x102C])
    row = curves()[n]
    src = int(row["pa_result"], 16)
    peak = int(row["standby_result"], 16)

    def loads(loc):
        return [
            k
            for k, v in d.items()
            if v.startswith("lhu ") and v.endswith(hex(loc - gp) + "($gp)")
        ]

    sites = loads(src)
    k = sites[-2]
    entry = next(j for j in range(k, 0, -4) if d[j].startswith("addiu $sp, $sp, -"))
    selector = None
    if d[entry - 4].startswith("lbu "):
        entry -= 4
        selector = gp + imm(d[entry])
    level = next(
        imm(d[j])
        for j in range(k - 4, k - 64, -4)
        if d[j].startswith("addiu ") and imm(d[j]) > 1024
    ) + next(imm(d[j]) for j in range(k - 4, k - 48, -4) if d[j].startswith("lbu "))
    end = next(j for j in range(k, k + 820, 4) if d[j] == "jr $ra")
    calls = [
        imm(d[j]) & 0x7FFFF for j in range(entry, end, 4) if d[j].startswith("jal ")
    ]
    clock = next(
        j for j in calls if d[j].startswith("lw $v0, ") and d[j + 4] == "jr $ra"
    )
    ticks = gp + imm(d[clock])
    assert clock + 12 in calls
    u = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32)
    u.mem_map(0, 65536)
    u.mem_map(0x1D000000, 0x80000)
    u.mem_write(0x1D000000, b)

    def skip(u, *args):
        u.reg_write(UC_MIPS_REG_V0, 0)
        u.reg_write(UC_MIPS_REG_PC, u.reg_read(UC_MIPS_REG_RA))

    for fn in set(calls) - {clock, clock + 12}:
        u.hook_add(UC_HOOK_CODE, skip, begin=BASE + fn, end=BASE + fn)

    def put(a, x, width=1):
        u.mem_write(a, x.to_bytes(width, "little"))

    def probe(power, elapsed, peak_val=0, initial=2, sequence=None):
        u.mem_write(0, bytes(0x6000))
        u.reg_write(UC_MIPS_REG_GP, 0xA0000000 + gp)
        u.reg_write(UC_MIPS_REG_SP, 0xA000F000)
        put(level, initial)
        put(cfg["tx"], 1)
        put(cfg["op"], 1)
        if selector:
            put(selector, code)
        put(src, power, 2)
        put(peak, peak_val, 2)
        for t,mean,tx in (sequence or [(10,power,1),(10+elapsed,power,1)]):
            put(src,mean,2)
            put(cfg["tx"],tx)
            put(ticks, t, 4)
            u.reg_write(UC_MIPS_REG_RA, BASE + 0x60000)
            u.emu_start(BASE + entry, BASE + 0x60000, count=3000)
            assert u.reg_read(UC_MIPS_REG_PC) == BASE + 0x60000
        return u.mem_read(level, 1)[0]

    # First RA15 test arms the timer. Later reads handle recovery.
    pin = min(
        j
        for j, v in d.items()
        if 0x2A00 < j < 0x3800
        and "0x6010(" in v
        and "0x8000" in d[j + 4]
        and d[j + 8].startswith("bnez")
    )
    if d[pin + 12].startswith("addiu "):
        assert any(
            j in loads(peak)
            and j - 4 in loads(peak - 2)
            and d[j + 4].startswith("sltu ")
            for j in range(pin - 180, pin, 4)
        )
        condition = "peak>=reverse"
    elif pin + 12 in loads(src):
        assert imm(d[pin + 16]) == 51
        condition = "corrected>=51"
        if pin + 24 in loads(peak - 2):
            assert imm(d[pin + 28]) == 101
            condition += " and reverse>=101"
    elif pin + 12 in loads(peak):
        assert (
            pin + 16 in loads(peak - 2)
            and d[pin + 20].startswith("sltu ")
            and imm(d[pin + 28]) in (11, 51)
        )
        condition = f"peak>=reverse and peak>={imm(d[pin + 28])}"
    else:
        assert (
            pin + 12 in loads(peak + 4)
            and pin + 16 in loads(peak - 2)
            and d[pin + 20].startswith("sltu ")
        )
        condition = "uncorrected_mean>=reverse"
    codes=[0, 1, 2, 3, 24, 25, 26, 27, 255]
    if gaps and selector:
        with (Path(__file__).resolve().parents[1]/"evidence/carrier-mean.csv").open() as f:
            actual=int(next(r["code"] for r in csv.DictReader(f) if r["build"]==n))
        if actual not in codes:codes.append(actual)
    for code in codes if selector else [0]:
        limit = (16000 if code == 3 else 12000) if i == 5 else imm(d[k + 4])
        assert probe(limit - 1, 999999, 30000) == 2 and probe(limit, 999999) == 1, (
            i,
            code,
            level,
            limit,
        )
        lo, hi = 0, 999999
        while hi - lo > 1:
            mid = (hi + lo) // 2
            if probe(limit, mid) == 1:
                hi = mid
            else:
                lo = mid
        assert probe(limit, lo) == 2 and probe(limit, hi, 30000) == 1
        mid_result = probe(limit, 999999, 0, 1)

        if levels:
            for initial in range(2 if n.endswith("pk5") else 3):
                def after(power,elapsed,peak_val=0):
                    return probe(power,elapsed,peak_val,initial)
                assert after(0,999999,65535)==initial
                if after(65535,999999)==initial:
                    assert all(after(x,999999)==initial for x in (limit-1,limit,limit+1,30000))
                    if not gaps:yield [n,hex(entry),hex(level),code if selector else "",initial,"","",initial]
                    continue
                def first(test,top):
                    bottom=0
                    while top-bottom>1:
                        middle=(top+bottom)//2
                        if test(middle):top=middle
                        else:bottom=middle
                    return top
                edge=first(lambda x:after(x,999999)!=initial,65535)
                tick=first(lambda t:after(edge,t)!=initial,999999)
                assert after(edge-1,999999,65535)==after(edge,tick-1)==initial
                assert after(edge,tick)==after(edge,tick,65535)==initial-1
                if gaps:
                    # Test exactly one observation below threshold or out of TX.
                    # An unsampled interval controls for elapsed time alone.
                    for kind,value,keyed in (("control",edge,1),("dip",edge-1,1),
                                             ("zero",0,1),("unkey",edge,0),("both",0,0)):
                        events=[(10,edge,1),(10+tick//2,value,keyed),(11+tick//2,edge,1),
                                (10+tick,edge,1)]
                        old=probe(edge,tick,0,initial,events)
                        new=probe(edge,tick,0,initial,events+[(11+tick//2+tick,edge,1)])
                        yield [n,hex(entry),code if selector else "",initial,edge,tick,kind,old,new]
                    continue
                yield [n,hex(entry),hex(level),code if selector else "",initial,edge,tick,initial-1]
            continue

        def readers(addr):
            return " ".join(
                f"{j:x}"
                + (
                    f"/{imm(d[j + 4])}"
                    if d[j + 4].startswith("sltiu ")
                    and d[j].split()[1] == d[j + 4].split()[2]
                    else ""
                )
                for j in loads(addr)
            )

        yield [
            n,
            hex(entry),
            hex(src),
            hex(peak),
            hex(selector) if selector else "",
            code if selector else "",
            limit,
            hi,
            mid_result,
            hex(pin),
            condition,
            readers(src),
            readers(peak),
        ]


if __name__ == "__main__":
    with open(sys.argv[2], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        gaps="--gaps" in sys.argv
        levels=gaps or "--levels" in sys.argv
        w.writerow("build routine selector_code initial first_dW first_tick event at_original_deadline at_new_deadline".split() if gaps else "build routine level_ram selector_code initial first_dW first_tick after".split() if levels else
            "build routine mean peak selector code limit_dW first_reduction_tick MID_after swr_pin qualification mean_sites peak_sites".split()
        )
        for job in jobs(Path(sys.argv[1])):
            w.writerows(assess(job,levels=levels,gaps=gaps))

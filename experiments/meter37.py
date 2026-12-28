"""Trace original CPU1 PEP conversion in a private paired RAM fixture."""

import csv, sys, hashlib
from pathlib import Path
from core_matrix import jobs
from matrix import CPU, dis
from calibration import profiles
from rf_layout import layout
from unicorn import UC_HOOK_MEM_READ
from unicorn.mips_const import UC_MIPS_REG_SP, UC_MIPS_REG_V0


def audit(job, root):
    i, name, b, _ = job
    key = hashlib.sha256(b).hexdigest()
    cfg = layout(key)
    cal = profiles()[key]["t"]["rows"]
    d = dis(b)
    gp = 65536 + int(d[0x102C].split()[-1], 0)

    def addr(k):
        return gp + int(d[k].split(", ")[1].split("(")[0], 0)

    a = next(
        k
        for k, s in d.items()
        if s.startswith("sh ") and s.endswith(hex(cfg["antenna_swr"] - gp) + "($gp)")
    )
    calls = [j for j in range(a, a + 620, 4) if d[j].startswith("jal ")]
    start, temp = calls[:2]
    end = next(k for k in range(temp + 8, temp + 120, 4) if d[k].startswith("sh "))
    raw = next(
        addr(k)
        for k in range(start + 8, temp, 4)
        if d[k].startswith("lhu ") and "($gp)" in d[k]
    )
    coeff = next(
        x
        for x in [178, 250]
        if any(d[k].endswith("zero, " + hex(x)) for k in range(start, temp, 4))
    )
    cpu = CPU(b, d)
    seen = []
    cpu.u.hook_add(
        UC_HOOK_MEM_READ, lambda u, access, ad, size, val, user: seen.append(ad & 65535)
    )
    for p in sorted(root.glob(f"{i}-*.ram")):
        data = p.read_bytes()
        helper = int(d[temp].split()[-1], 0) & 0x3FFFF
        taddr = addr(
            next(
                k
                for k in range(helper, helper + 160, 4)
                if d[k].startswith("lbu ")
                and d[k + 4].startswith("sltiu ")
                and d[k + 4].endswith(", 0x30")
            )
        )

        import struct

        tag = struct.pack("<6H", 84, 84, 43, 155, 22, 111)
        if p.stem == f"{i}-ptt":
            assert data.count(tag) == 1
        peak = data.index(tag)

        def readers(slot):
            return " ".join(
                hex(k)
                for k, s in d.items()
                if s.startswith(("lh ", "lhu "))
                and s.endswith(", " + hex(slot - gp) + "($gp)")
            )

        def sample(adc, change=None, heat=None, drive=84):
            cpu.u.mem_write(0, data)
            cpu.put(peak, drive, 2)
            cpu.put(peak + 2, drive, 2)
            cpu.put(raw, adc, 2)
            cpu.put(raw - 2, adc, 2)
            if heat is not None:
                cpu.put(taddr, heat, 1)
            if change:
                for x in cal:
                    if x["field"].startswith(change[0]):
                        cpu.put(x["ram"], change[1], 1)
            cpu.u.reg_write(UC_MIPS_REG_SP, 0xA0007000)
            seen.clear()
            cpu.run(start - 4, temp + 8)
            scalar = cpu.u.reg_read(UC_MIPS_REG_V0)
            cpu.run(temp + 8, end + 4)
            return cpu.get(addr(end)) & 65535, scalar

        from unicorn.mips_const import UC_MIPS_REG_A0, UC_MIPS_REG_0

        pin = next(k for k in range(end + 4, end + 160, 4) if d[k].startswith("sh "))
        arg = d[pin].split(", ")[1]
        caller = next(
            k
            for k, s in d.items()
            if s.startswith("jal ") and d.get(k + 4) == "lhu $a0, " + arg and k > a
        )
        panel = int(d[caller].split()[-1], 0) & 0x3FFFF
        store = next(
            k
            for k in range(panel, panel + 400, 4)
            if d[k].startswith("sh ") and ", 6(" in d[k]
        )

        def reading(v):
            cpu.u.mem_write(0, data)
            cpu.u.reg_write(UC_MIPS_REG_A0, v)
            cpu.u.reg_write(UC_MIPS_REG_SP, 0xA0007000)
            cpu.run(panel, store - 4)
            reg = int.from_bytes(b[store : store + 4], "little") >> 16 & 31
            return cpu.u.reg_read(UC_MIPS_REG_0 + reg)

        result = dict(
            id=i,
            build=name,
            fixture=p.stem,
            conversion=hex(start),
            pa_result=hex(addr(end)),
            standby_result=hex(addr(pin)),
            standby_renderer=hex(panel),
            coeff=coeff,
            temperature_helper=hex(int(d[temp].split()[-1], 0) & 0x3FFFF),
        )
        samples = [0, 7, 8, 11, 35, 111, 160, 222, 387, 511, 720, 850, 1023]
        for adc in samples:
            base, scale = sample(adc)
            (gain,) = [
                x for x in cal if x["ram"] in seen and x["field"].startswith("RF ")
            ]
            pct = data[gain["ram"]]
            stop = pin - 8 if d[pin - 8].startswith("divu ") else pin
            cpu.run(end, stop)
            pep = (
                cpu.u.reg_read(
                    UC_MIPS_REG_0
                    + ((int.from_bytes(b[pin : pin + 4], "little") >> 16) & 31)
                )
                & 65535
            )
            expected = ((adc * 10000 // 310) ** 2 // 10000) * coeff // 1000
            assert pep == expected and base == expected * pct // 100 * scale // 1000, (
                i,
                adc,
                pep,
                expected,
                base,
                pct,
                scale,
            )
            if i == 24 and adc in (111, 160):
                cpu.run(stop, pin + 104)
                net = cpu.get(addr(pin)) & 65535
                result[f"net_{adc}"] = reading(net) / 10
                assert net == pep - 5, (net, pep)
            disp = reading(pep)
            if adc in (111, 160):
                result[f"pa_{adc}"] = base / 10
                result[f"stby_{adc}"] = disp / 10
        base, scale = sample(111)
        for prefix in ["P0 ", "P1 "]:
            if any(x["field"].startswith(prefix) for x in cal):
                assert sample(111, (prefix, 35)) == (base, scale)
        for change in [0, 50, 100, 150, 200]:
            assert (
                sample(111, ("RF ", change))[0]
                == (111 * 10000 // 310) ** 2
                // 10000
                * coeff
                // 1000
                * change
                // 100
                * scale
                // 1000
            )
        for heat in [24, 29, 30, 32, 34, 36, 38, 40, 42, 44, 46, 48, 60]:
            value, scalar = sample(111, heat=heat)
            assert (
                value
                == (111 * 10000 // 310) ** 2
                // 10000
                * coeff
                // 1000
                * pct
                // 100
                * scalar
                // 1000
            )
            result[f"temp_{heat}"] = scalar
        result.update(
            rf=gain["field"],
            rf_ee=hex(gain["ee"]),
            rf_pct=pct,
            temp_per_mille=scale,
            standby_per_100=reading(100),
        )
        result.update(stby_table="", loader="", eeprom_base="")
        if not name.endswith("pk1"):
            divide = next(
                k for k in range(panel, panel + 256, 4) if d[k].startswith("div ")
            )
            g = [
                d[k].split()[-1]
                for k in range(panel, divide, 4)
                if d[k].startswith("addiu ")
                and len(d[k].split()[-1]) == 6
                and d[k].split()[-1].startswith("0x1")
            ][-1]
            loader = next(
                k
                for k, s in d.items()
                if s.startswith("addiu ")
                and s.endswith(", " + g)
                and d.get(k + 4, "") == "addiu $a0, $s2, 0x30"
                and d.get(k + 8, "").startswith("jal ")
            )
            result.update(stby_table=g, loader=hex(loader), eeprom_base="0x0030")
        result.update(
            an4_max="",
            an4_mean="",
            max_reads="",
            mean_reads="",
            drive_cell="",
            drive_reads="",
            max_error_w="",
        )
        if p.stem == f"{i}-ptt":
            from power_pickoff import sample as inverse

            result.update(
                an4_max=hex(peak),
                an4_mean=hex(peak + 2),
                max_reads=readers(peak),
                mean_reads=readers(peak + 2),
            )
            result.update(drive_cell="", drive_reads="")
            if readers(peak):
                ret = next(k for k in range(pin, pin + 500, 4) if d[k] == "jr $ra")
                store_k = next(
                    k for k in range(ret + 4, pin, -4) if d[k].startswith("sh ")
                )
                result.update(
                    drive_cell=hex(addr(store_k)), drive_reads=readers(addr(store_k))
                )
                for drive in [0, 84, 160, 511, 1023]:
                    sample(111, drive=drive)
                    # A divisor for the intervening reflected-power path
                    # was initialized above our isolated replay entry point.
                    for j in range(start - 1200, start, 4):
                        if d[j] in ("addiu $s1, $zero, 0x96", "addiu $s6, $zero, 0x96"):
                            cpu.run(j, j + 4)
                    cpu.run(end, min(ret, store_k))
                    reg = (
                        int.from_bytes(b[store_k : store_k + 4], "little") >> 16
                    ) & 31
                    drive_value = cpu.u.reg_read(UC_MIPS_REG_0 + reg)
                    assert (
                        drive_value
                        == ((drive * 10000 // 310) ** 2 // 10000) * 280 // 10000
                    ), (i, drive, drive_value)
            errors = []
            for op in (False, True):
                for heat in [24, 36, 48] if op else [24]:
                    for w in (5, 25, 50, 100):
                        a, dw, clipped = inverse(name, w, op, heat)
                        assert not clipped
                        for drive in (0, 511, 1023):
                            pa, _ = sample(a, heat=heat, drive=drive)
                            cpu.run(end, stop)
                            fwd = (
                                cpu.u.reg_read(
                                    UC_MIPS_REG_0
                                    + (
                                        (
                                            int.from_bytes(b[pin : pin + 4], "little")
                                            >> 16
                                        )
                                        & 31
                                    )
                                )
                                & 65535
                            )
                            measured = pa if op else reading(fwd)
                            assert measured == dw, (i, w, op, a, measured, dw)
                        errors.append(abs(dw - 10 * w))
            result["max_error_w"] = max(errors) / 10
        yield result


if __name__ == "__main__":
    with open(sys.argv[3], "w", newline="") as out:
        completed = set()
        for job in jobs(Path(sys.argv[1])):
            for row in audit(job, Path(sys.argv[2])):
                if not out.tell():
                    writer = csv.DictWriter(
                        out,
                        fieldnames=list(dict.fromkeys([*row, "net_111", "net_160"])),
                    )
                    writer.writeheader()
                writer.writerow(row)
                completed.add(row["id"])
        if completed != set(range(37)):
            raise ValueError("Missing firmware or RAM fixtures")

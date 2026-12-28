"""Isolated PIC32 instruction benchmark. Both solvers receive the same three ADC ratios."""

import csv, sys, struct, math, statistics
from pathlib import Path
from build import command, OUT, ROOT, ZIG, ELFFile

sys.path.insert(0, str(ROOT.parent / "simulator"))
from unicorn import Uc, UC_ARCH_MIPS, UC_MODE_MIPS32, UC_HOOK_CODE
from unicorn.mips_const import (
    UC_MIPS_REG_A0,
    UC_MIPS_REG_A1,
    UC_MIPS_REG_A2,
    UC_MIPS_REG_SP,
    UC_MIPS_REG_RA,
    UC_MIPS_REG_V0,
)
from atu_restart import Bench, trials
from scalar_fit import probes
from plant import swr, gamma
from rf_network import Network


def compile_fit():
    OUT.mkdir(exist_ok=True)
    cfg = ["-target", "mipsel-freestanding", "-mcpu=mips32r2+soft_float"]
    command(
        "build-obj",
        ZIG.parent / "lib/compiler_rt.zig",
        *cfg,
        "-O",
        "ReleaseSmall",
        "-ffunction-sections",
        "-femit-bin=build/soft.o",
    )
    command(
        "cc",
        *cfg,
        "-msoft-float",
        "-ffreestanding",
        "-fno-pic",
        "-fno-stack-protector",
        "-Os",
        "-c",
        "match.c",
        "-o",
        "build/match.o",
    )
    command(
        "ld.lld",
        "-m",
        "elf32ltsmip",
        "--gc-sections",
        "-e",
        "fit_float",
        "-u",
        "fit_integer",
        "-u",
        "analytic",
        "-Ttext",
        "0x9d002000",
        "build/match.o",
        "build/soft.o",
        "-o",
        "build/fit.elf",
    )


class Runner:
    def __init__(self):
        self.u = u = Uc(UC_ARCH_MIPS, UC_MODE_MIPS32)
        u.mem_map(0, 0x10000)
        u.mem_map(0x1D000000, 0x40000)
        with (OUT / "fit.elf").open("rb") as f:
            e = ELFFile(f)
            for s in e.iter_sections():
                if s["sh_flags"] & 2:
                    u.mem_write(s["sh_addr"] & 0x1FFFFFFF, s.data())
            self.pc = {
                s.name: s["st_value"]
                for s in e.get_section_by_name(".symtab").iter_symbols()
            }
        u.hook_add(UC_HOOK_CODE, self.step)

    def step(self, *args):
        self.count += 1

    def call(self, name, *args):
        u = self.u
        for reg, arg in zip([UC_MIPS_REG_A0, UC_MIPS_REG_A1, UC_MIPS_REG_A2], args):
            u.reg_write(reg, arg)
        u.reg_write(UC_MIPS_REG_RA, 0x9D001000)
        u.reg_write(UC_MIPS_REG_SP, 0xA000F000)
        self.count = 0
        u.emu_start(self.pc[name], 0x9D001000, count=30000)
        if self.count >= 30000:
            raise RuntimeError(name)
        return u.reg_read(UC_MIPS_REG_V0), self.count

    def solve(self, v, f, mode):
        self.u.mem_write(0x1000, struct.pack("<6i", *v))
        ok, cost = self.call(mode, 0xA0001000, 0xA0001100)
        if not ok:
            return None, cost, [], 0
        z = complex(*struct.unpack("<2i", self.u.mem_read(0x1100, 8))) / 200
        n, work = self.call("analytic", f, 0xA0001100, 0xA0001200)
        assert n <= 4
        return (
            z,
            cost,
            [
                struct.unpack("<3i", self.u.mem_read(0x1200 + 12 * i, 12))
                for i in range(n)
            ],
            work,
        )


def measure(b, p):
    b.window(p, 75)
    f, r = b.sums
    return (10000 * r + f // 2) // f


def calibrate(f, seed, tol, noise, l, c, unit=None):
    b = Bench(f, 50 + 0j, noise, seed, tol)
    if unit is not None:
        b.network = unit
    # Independent offset for the reference run, same component realization.
    from reference_tune import MatchedDetector, PROFILES

    b.det = MatchedDetector(seed + 17011, *PROFILES[noise])
    model = Network(tolerance=0)

    def units(i, j):
        a, y = model.components(f, i, j)
        v = measure(b, (i, j, 0)) / 10000
        lo, hi = 0.75, 1.25
        for _ in range(16):
            mid = (lo + hi) / 2
            series = a * mid if i else a
            shunt = (
                y
                if i
                else (y - model.components(f, 0, 0)[1]) * mid
                + model.components(f, 0, 0)[1]
            )
            if gamma(1 / (1 / (50 + series) + shunt)) < v:
                lo = mid
            else:
                hi = mid
        return mid

    _, _, x, bn = probes(f)
    return round(x * 10000 * units(l, 0)), round(bn * 10000 * units(0, c))


def replay(runner, task):
    key, f, z, noise, seed, tol = task
    l, c, x, b = probes(f)
    bench = Bench(f, z, noise, seed, tol)
    values = [measure(bench, p) for p in [(0, 0, 0), (l, 0, 0), (l, c, 0)]]
    for label, xb in [
        ("nominal", (round(x * 10000), round(b * 10000))),
        ("reference", calibrate(f, seed, tol, noise, l, c)),
    ]:
        for mode in ["fit_integer", "fit_float"]:
            est, cost, settings, work = runner.solve(
                [*values, *xb, round(math.pi * f * 0.005)], f, mode
            )
            scores = [swr(bench.load(s)) for s in settings]
            yield dict(
                case=key,
                kHz=f,
                profile=noise,
                tolerance=tol,
                calibration=label,
                mode=mode,
                rho0=values[0],
                rhoL=values[1],
                rhoLC=values[2],
                x=xb[0],
                b=xb[1],
                instructions=cost,
                match_instructions=work,
                R=z.real,
                X=z.imag,
                Rfit=est.real if est else None,
                Xfit=est.imag if est else None,
                error=abs(est - z) if est else None,
                candidates=len(scores),
                best_seed=min(scores, default=None),
            )


if __name__ == "__main__":
    compile_fit()
    runner = Runner()
    with open(sys.argv[2], "w", newline="") as f:
        for i, t in enumerate(trials(Path(sys.argv[1]))):
            rows = list(replay(runner, t))
            if i == 0:
                print(rows[0], flush=True)
                w = csv.DictWriter(f, fieldnames=rows[0])
                w.writeheader()
            w.writerows(rows)
            if i % 100 == 0:
                f.flush()

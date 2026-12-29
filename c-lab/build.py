"""Build local, freestanding MIPS32r2 test guests. Never emits a vendor container."""

from contextvars import ContextVar
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / ".tools"))
from importlib.util import find_spec
from elftools.elf.elffile import ELFFile

OUT = ROOT / "build"
_zig = find_spec("ziglang")
ZIG = Path(_zig.origin).with_name("zig.exe" if os.name == "nt" else "zig") if _zig else "zig"


def command(*args):
    subprocess.run([ZIG, *args], cwd=ROOT, check=True)


image_dirs=ContextVar("image_dirs",default={})

def image_file(side):
    suffix = "-state" if str(side).endswith("watch") else ""
    return image_dirs.get().get(str(side)[0],OUT) / f"cpu{side}{suffix}.elf"


def readback(side):
    with image_file(side).open("rb") as f:
        elf = ELFFile(f)
        if (
            elf["e_entry"] != 0x9D001000
            or not elf.little_endian
            or elf["e_machine"] != "EM_MIPS"
        ):
            raise ValueError("Invalid ELF target")
        for name, expected in [
            (".vector", 0x9D000200),
            (".start", 0x9D001000),
            (".idle", 0x9D001100),
            (".bss", 0xA0000100),
        ]:
            if elf.get_section_by_name(name)["sh_addr"] != expected:
                raise ValueError("Unexpected address: " + name)
        image = bytearray(b"\xff" * 0x40000)
        end = 0
        for section in elf.iter_sections():
            if (
                not section["sh_flags"] & 2
                or section["sh_type"] == "SHT_NOBITS"
                or not section.data_size
            ):
                continue
            start = section["sh_addr"] - 0x9D000000
            stop = start + section.data_size
            if not 0 <= start < stop <= len(image):
                raise ValueError(section.name)
            image[start:stop] = section.data()
            end = max(end, stop)
        return bytes(image[: (end + 4095) & ~4095])


def build(watch=False, quiet=False, strict=False, autonomous=False, page_test=False, graphics=False):
    if graphics and (not autonomous or page_test):
        raise ValueError("graphics is an AUTO CPU1 variant")
    if page_test and not autonomous:
        raise ValueError('page_test requires autonomous')
    if autonomous and not watch:
        raise ValueError("autonomous requires WATCH")
    OUT.mkdir(exist_ok=True)
    from tune_tables import generate_tune

    generate_tune(OUT / "tune.inc")
    if watch:
        from profiles import generate

        generate(OUT / "profiles.inc")
        from panel_font import generate_font

        generate_font(OUT / "panel.inc")
        from serial_layout import generate as transfer_maps

        transfer_maps(OUT / "transfer.inc")
    if strict and not watch:
        raise ValueError("strict peer needs WATCH")
    for side in ([1] if graphics else [2] if strict and not autonomous else [1, 2]):
        if autonomous:
            strict = side == 2
        target = "2strictwatch" if strict else f"{side}watch" if watch else side
        if autonomous:
            target = "1graphic" if graphics else "1page" if page_test and side==1 else f"{side}auto"
        objects = []
        for src in (
            [
                "startup.S",
                "hal.c",
                "watch.c",
                "relay_lock.c",
                "board_probe.c",
                "telemetry.c",
                "transfer.c",
                "panel.c",
                "tiles.c",
                "protection.c",
                "unified.c",
                "counter_fit.c",
                "scalar.c",
                "match.c",
                "tune_memory.c",
                "plateau.c",
                "profile.c",
                "standby.c",
                "settings.c",
                "dependencies.c",
                "menu.c",
                "remote.c",
            ]
            if watch and side == 1
            else ["startup.S", "hal.c", "cat_peer.c", "board_probe.c"]
            if watch
            else [
                "startup.S",
                "hal.c",
                "common.c",
                *(
                    ["remote.c", "scalar.c", "match.c", "tune_memory.c", "plateau.c"]
                    if side == 1
                    else []
                ),
                f"cpu{side}.c",
            ]
        ):
            obj = OUT / f"{target}-{src}.o"
            command(
                "cc",
                "-target",
                "mipsel-freestanding",
                "-mcpu=mips32r2",
                "-fno-pic",
                "-ffreestanding",
                "-fno-builtin",
                "-fno-stack-protector",
                "-Os",
                "-mllvm",
                "-disable-mips-delay-filler",
                "-Wall",
                "-Werror",
                f"-DROLE={side}",
                f"-DAUTONOMOUS={int(autonomous)}",
                f"-DAUTO_GRAPHICS={int(graphics)}",
                f"-DPAGE_TEST={int(page_test and side==1)}",
                f"-DSTRICT_PEER={int(strict)}",
                "-DINTEGER_ONLY",
                f"-DWATCH={int(watch)}",
                "-c",
                src,
                "-o",
                obj,
            )
            objects.append(obj)
        command(
            "ld.lld",
            "-m",
            "elf32ltsmip",
            "-T",
            "lab.ld",
            *objects,
            "-o",
            image_file(target),
        )
        if not quiet:
            print(f"CPU{target}: {len(readback(target))} bytes")


if __name__ == "__main__":
    build()

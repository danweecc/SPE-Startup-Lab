"""Select the virtual CPU2 board profile before its first instruction."""

import struct
import secrets

from settings import Core, catalog, layout, readback


def location(pc):
    from build import ELFFile, image_file

    with image_file("2strictwatch").open("rb") as file:
        table = ELFFile(file).get_section_by_name(".symtab")
        for symbol in table.iter_symbols():
            delta = pc - symbol["st_value"]
            if (
                symbol["st_info"]["type"] == "STT_FUNC"
                and 0 <= delta < symbol["st_size"]
            ):
                return f"{symbol.name}+0x{delta:x}"
    return "(no symbol)"


def create_peer(i, *, retained=None, wdt_reset=False, seed=None):
    image = bytearray(readback("2strictwatch"))
    family = int(catalog()[i]["name"][-1])
    if not 0 <= i < 37 or not 1 <= family <= 5 or any(image[0x1F00:0x1F14]):
        raise ValueError("Unexpected profile or missing blank identity record")
    struct.pack_into(
        "<5I", image, 0x1F00, 0x53504332, i, int(not (layout(i) & 255)), family, seed or secrets.randbits(32) or 1
    )
    p = Core(bytes(image), 1, 0, strict=True, retained=retained, wdt_reset=wdt_reset)
    p.boot_seed = struct.unpack_from('<I',image,0x1F10)[0]
    p.session = p.c.get(0x80) if retained is not None and not wdt_reset else p.boot_seed
    from lab import IO

    required = {
        0xF000: 0x80000,
        0x81000: 0x1000,
        0x9000: 0x8000,
        0x9020: 0xF05,
        0x9060: 0xFEF8,
        0x6000: 0x8000,
        0x6200: 0x8000,
        0x6040: 233,
        0x6240: 233,
        0x6010: 0x1400,
        0x6210: 0x1400,
        0x5A00: 0x80008A20,
        0x5A30: 8,
    }
    for offset, value in required.items():
        if p.c.get(IO + offset) != value:
            raise RuntimeError(f"CPU2 initialization mismatch at {offset:x}")
    if (
        p.cp[11, 0] != 18000
        or p.cp[15, 1] != 0x9D000000
        or p.lines[1] & 0xC000 != 0xC000
        or (p.lines[5] & 1) != int(family != 1)
    ):
        raise RuntimeError("CPU2 startup interlock mismatch")
    p.port[0] = 1
    p.port[3] = 0x4000
    p.adc[1] = p.adc[2] = 0
    p.adc[8] = 75
    return p

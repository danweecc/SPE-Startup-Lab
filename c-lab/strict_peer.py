"""Select the virtual CPU2 board profile before its first instruction."""

import struct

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


def create_peer(i):
    image = bytearray(readback("2strictwatch"))
    family = int(catalog()[i]["name"][-1])
    if not 0 <= i < 37 or not 1 <= family <= 5 or any(image[0x1F00:0x1F10]):
        raise ValueError("Unexpected profile or missing blank identity record")
    struct.pack_into(
        "<4I", image, 0x1F00, 0x53504332, i, int(not (layout(i) & 255)), family
    )
    p = Core(bytes(image), 1, 0, strict=True)
    p.port[0] = 1
    p.port[3] = 0x4000
    p.adc[1] = p.adc[2] = 0
    p.adc[8] = 75
    return p

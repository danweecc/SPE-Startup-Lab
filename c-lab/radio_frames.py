"""Frequency fixtures for the virtual CAT ports. Units are kHz."""


def frame(row, khz):
    if not 0 <= khz < 100000:
        raise ValueError("Expected a frequency below 100 MHz")
    name = row["radio"]
    m = int(row["model_code"] or -1)
    if name == "ICOM":
        return (
            bytes.fromhex("fefe00a400")
            + bytes.fromhex(f"{khz * 1000:010d}")[::-1]
            + b"\xfd"
        )
    if name == "KENWOOD":
        return f"FA{khz * 1000:011d};".encode()
    if name in ("FLEX-RADIO", "ELECRAFT"):
        return f"IF{khz * 1000:011d};".encode()
    if name == "TEN-TEC":
        return b"@A" + (khz * 1000).to_bytes(4, "big") + b"\r"
    if name != "YAESU" or m == 14:
        return b""
    if m >= 12:
        digits = 9 if m == 13 and int(row["id"]) != 24 else 8
        return f"FA{khz * 1000:0{digits}d};".encode()
    if m in (2, 4):
        return bytes.fromhex(f"{khz * 100:08d}01")
    b = bytearray(16)
    if m == 1:
        b[5:8] = bytes.fromhex(f"{khz:06d}")
    elif m == 11:
        digits = f"{khz:05d}"
        b[2:5] = bytes.fromhex(digits[::-1] + "0")
    elif m == 10:
        b[1:5] = bytes.fromhex(f"{khz * 100:08d}")[::-1]
    else:
        scale = {0: 800, 3: 100, 5: 100, 6: 1000, 7: 25600, 8: 25600, 9: 1600}[m]
        b[1:5] = (khz * scale).to_bytes(4, "big")
    return bytes(b)

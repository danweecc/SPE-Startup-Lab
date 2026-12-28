"""Read-only paired boot status for strict replacement firmware on localhost."""
from binascii import crc_hqx
import struct
from typing import NamedTuple


class Boot(NamedTuple):
    cpu1: int
    cpu2: int
    uptime_ms: int
    phase: int
    flags: int
    mode: int
    mask: int

    def confirmed(self):
        return bool(self.flags & 1 and self.cpu1 and self.cpu2)

    def change(self, previous):
        if not (self.confirmed() and previous.confirmed()):
            return "unconfirmed"
        return ("same", "CPU1 only", "CPU2 only", "both")[
            (self.cpu1 != previous.cpu1) + 2 * (self.cpu2 != previous.cpu2)
        ]


def decode(data):
    if len(data) != 24 or data[:6] != b"SP\x01\x03\x04\x00":
        raise ValueError("invalid boot frame")
    if crc_hqx(data[:-2], 65535) != int.from_bytes(data[-2:], "little"):
        raise ValueError("invalid boot CRC")
    return Boot(*struct.unpack_from("<IIIBBBB", data, 6))


def query(bridge):
    from settings_lab import receive
    bridge.s.sendall(bytes([1, 6, 85, 85, 85, 1, 0xa5, 0xa5]))
    data = bytearray()
    for _ in range(128):
        tag, size = receive(bridge.s, 2)
        packet = receive(bridge.s, size)
        if tag == 1:
            data.extend(packet)
            if len(data) >= 24:
                return decode(data)
        elif tag != 4:
            raise ValueError("unexpected bridge packet")
    raise TimeoutError("strict paired boot response missing")


if __name__ == "__main__":
    from serial_config import Socket
    import sys
    bridge = Socket(int(sys.argv[1]) if len(sys.argv)>1 else 17332)
    try:
        bridge.s.settimeout(5)
        print(query(bridge))
    finally:
        bridge.close()

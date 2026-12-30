"""Simulate two Icom radios and read the same virtual amplifier over USB."""

import argparse
import socket
import time
from contextlib import ExitStack


def frequency(hz):
    # CI-V broadcast, source A4, command 00, least significant BCD pair first.
    return bytes.fromhex("FE FE 00 A4 00") + bytes.fromhex(f"{hz:010d}")[::-1] + b"\xfd"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seconds", type=float, default=10)
    parser.add_argument(
        "--cat-only", action="store_true", help="Leave USB available for SPE-dash"
    )
    args = parser.parse_args()
    with ExitStack() as stack:

        def connect(port):
            return stack.enter_context(
                socket.create_connection(("127.0.0.1", port), timeout=5)
            )

        radios = [connect(17334), connect(17335)]
        usb = None if args.cat_only else connect(17332)
        print("CAT1 14.250 MHz, CAT2 7.100 MHz. Press INPUT on the virtual panel.")
        stop = time.monotonic() + args.seconds
        while time.monotonic() < stop:
            for radio, hz in zip(radios, (14250000, 7100000)):
                radio.sendall(frequency(hz))
            if usb:
                usb.sendall(bytes.fromhex("55 55 55 55 55 01 80 80"))
                reply = bytearray()
                while len(reply) < 371:
                    chunk = usb.recv(371 - len(reply))
                    if not chunk:
                        raise EOFError("USB disconnected")
                    reply.extend(chunk)
                if reply[:3] != b"\xaa" * 3 or sum(
                    reply[7:-2]
                ) & 65535 != int.from_bytes(reply[-2:], "little"):
                    raise ValueError("Unexpected LCD reply")
                print("USB LCD checksum OK")
            time.sleep(0.25)


if __name__ == "__main__":
    main()

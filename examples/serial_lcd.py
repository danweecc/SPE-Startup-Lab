"""Optional dependency: python -m pip install pyserial"""
import argparse
import serial


def lcd(port):
    request = bytes.fromhex("55 55 55 55 55 01 80 80")
    if port.write(request) != len(request):
        raise IOError("Short write")
    frame = port.read(371)
    if len(frame) != 371:
        raise TimeoutError(f"Expected 371 bytes, received {len(frame)}")
    if frame[:3] != b"\xaa" * 3 or sum(frame[7:-2]) % 65536 != int.from_bytes(frame[-2:], "little"):
        raise ValueError("Bad LCD header or checksum")
    return frame[9:329]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("device", nargs="?", default="socket://127.0.0.1:17332")
    parser.add_argument("--baud", type=int, default=9600)
    args = parser.parse_args()
    # The same function accepts a serial device name and a raw TCP URL.
    with serial.serial_for_url(args.device, baudrate=args.baud, timeout=5) as port:
        print("Verified LCD, first row", lcd(port)[:40].hex(" "))

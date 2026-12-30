"""Read a stock LCD through the loopback simulator only. No serial devices."""
import argparse
import socket
import time


def read_lcd(raw=False, remote=False):
    raw = raw or remote
    with socket.create_connection(("127.0.0.1", 17336 if remote else 17332), timeout=5) as s:
        deadline = time.monotonic() + 15

        def receive(n):
            data = bytearray()
            while len(data) < n:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    raise TimeoutError("No complete LCD reply")
                s.settimeout(remaining)
                chunk = s.recv(n-len(data))
                if not chunk:
                    raise EOFError("Simulator disconnected")
                data.extend(chunk)
            return bytes(data)

        request = bytes.fromhex("55 55 55 55 55 01 80 80")
        if raw:
            s.sendall(request)
            reply = receive(371)
        else:
            s.sendall(b"SPELAB2\n")
            if receive(4) != b"LAB2":
                raise ValueError("Expected LAB2")
            reply = bytearray()
            start = None
            while len(reply) < 371:
                tag, size = receive(2)
                body = receive(size)
                if tag == 4 and size == 8:
                    now = int.from_bytes(body, "little")
                    if start is None:
                        start = now
                        s.sendall(bytes([1,len(request)]) + request)
                    elif now-start > 2_000_000:
                        raise TimeoutError("Two simulated seconds without a complete reply")
                elif tag == 1:
                    reply.extend(body)
                else:
                    raise ValueError("Unexpected LAB2 frame")
        if len(reply)!=371 or reply[:8]!=bytes.fromhex("aa aa aa 6a 01 95 fe 01"):
            raise ValueError("Unexpected LCD packet")
        if sum(reply[7:-2]) & 65535 != int.from_bytes(reply[-2:],"little"):
            raise ValueError("LCD checksum mismatch")
        return bytes(reply[9:329])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--raw",action="store_true")
    parser.add_argument("--remote", action="store_true", help="Read raw PORT remote on 17336 instead of USB")
    args = parser.parse_args()
    cells = read_lcd(args.raw, args.remote)
    print("Verified LCD packet. Raw glyph codes, 8 rows of 40 cells")
    for i in range(0,320,40):
        print(cells[i:i+40].hex(" "))

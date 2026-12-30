"""Offline Icom broadcast and cooperatively inhibited exciter for Startup Lab."""

import argparse
import json
import socket
import time
from three_ports import frequency


def exchange(stream, op, **params):
    stream.write(json.dumps(dict(op=op, **params)).encode() + b"\n")
    stream.flush()
    reply = json.loads(stream.readline(8192))
    if "error" in reply:
        raise ValueError(reply["error"])
    return reply


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--radio", type=int, choices=(1, 2), default=1)
    parser.add_argument("--hz", type=int, default=7140000)
    parser.add_argument("--watts", type=float, default=5)
    parser.add_argument("--seconds", type=float, default=2)
    parser.add_argument("--open-alc", action="store_true")
    args = parser.parse_args()

    def connect(port):
        return socket.create_connection(("127.0.0.1", port), timeout=3)

    with connect(17333 + args.radio) as cat, connect(17338) as wire, wire.makefile(
        "rwb"
    ) as control:
        request = dict(
            radio=args.radio, frequency_hz=args.hz, ptt=True, alc=not args.open_alc
        )
        cat.setblocking(False)
        started = time.monotonic()
        next_cat = 0
        keyed = active = False
        try:
            while True:
                now = time.monotonic() - started
                if now >= next_cat:
                    cat.sendall(frequency(args.hz))
                    next_cat = now + 0.1
                try:
                    if not cat.recv(4096):
                        raise ConnectionError("CAT disconnected")
                except BlockingIOError:
                    pass
                if now > 0.5 and not keyed:
                    exchange(control, "set", power_w=0, **request)
                    keyed = True
                state = exchange(control, "get")
                allowed = state["permit"] == args.radio
                if keyed and allowed and not active:
                    exchange(control, "set", power_w=args.watts, **request)
                    active = True
                    end = now + args.seconds
                if active and (not allowed or now >= end):
                    break
                if not active and now > 5:
                    raise TimeoutError("No TX permit, check OPERATE and input")
                print(
                    f'{state["ms"]:9.1f} ms   permit {state["permit"]}   {state["drive_w"]:.2f} W   ALC {state["alc_v"]:.2f} V',
                    flush=True,
                )
                time.sleep(0.025)
        finally:
            exchange(control, "release")
            print("Released")


if __name__ == "__main__":
    main()

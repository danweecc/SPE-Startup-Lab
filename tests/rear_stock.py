"""Exercise stock PORT and AUX simultaneously, without an attached virtual USB."""

import sys
from pathlib import Path
from contextlib import ExitStack
from unittest.mock import patch
import socket, json

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from web_lab import Lab
from rear import endpoints


def trial(path):
    lab = Lab()
    lab.install(path.read_bytes(), path.name)
    lab.running = False
    r = lab.r
    r.io.set(0, False)
    lab.advance(3600)
    with ExitStack() as stack:
        with patch(
            "web_lab.endpoints", return_value=dict.fromkeys(endpoints(True, True), 0)
        ):
            lab.command(dict(op="tcp", enabled=True, rear=True, remote=True))
        stack.callback(lab.close_tcp)
        streams = {}
        for name, port in lab.tcp.addresses().items():
            s = stack.enter_context(
                socket.create_connection(("127.0.0.1", port), timeout=2)
            )
            streams[name] = stack.enter_context(s.makefile("rwb", buffering=0))
        streams["REMOTE"].write(bytes.fromhex("5555555555018080"))
        streams["ANT"].write(b"FA;")
        streams["AUX"].write(b'{"op":"get"}\n')
        lab.advance(900)

        def read(name, n):
            data = b""
            while len(data) < n:
                b = streams[name].read(n - len(data))
                assert b
                data += b
            return data

        assert read("REMOTE", 371).startswith(b"\xaa" * 3)
        assert read("ANT", 14).startswith(b"FA")
        assert json.loads(streams["AUX"].readline())["aux"]["enable1"]
        io = streams["IO"]
        io.write(b'{"op":"remote","radio":1,')
        lab.advance(5)
        assert not r.io.level[4]
        io.write(b'"on":true}\n{"op":"get"}\n')
        lab.advance(10)
        for _ in range(2):
            assert json.loads(io.readline())["remote_on"][0]
        io.write(
            b'{"op":"set","radio":1,"frequency_hz":7140000,"ptt":true,"power_w":0}\n'
        )
        lab.advance(15)
        assert json.loads(io.readline())["ptt"] == 1
        with patch(
            "rear.time.monotonic", return_value=lab.tcp.links["IO"].deadline + 1
        ):
            lab.tcp.poll(r)
        assert not r.io.level[4] and not r.ptt and not r.io.online
    print("PASS", path.name)


if __name__ == "__main__":
    trial(Path(sys.argv[1]))

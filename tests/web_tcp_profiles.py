"""Run from repo root. Verify both CAT frequencies and USB on each AUTO profile."""

from concurrent.futures import ProcessPoolExecutor
import socket
from contextlib import ExitStack
from unittest.mock import patch
from web_pickup_trials import operating, catalog
from bridge import PORTS
from radio_frames import frame


def check(name):
    lab, send, r = operating(name)
    with ExitStack() as stack:
        with patch.dict(PORTS, dict.fromkeys(PORTS, 0)):
            send("tcp", enabled=True)
        stack.callback(lab.close_tcp)
        usb, a, b = [
            stack.enter_context(
                socket.create_connection(("127.0.0.1", port), timeout=2)
            )
            for port in lab.tcp.addresses().values()
        ]
        for i in range(2):
            if i:
                send("key", key=1)
            for _ in range(3):
                for s, f in ((a, 14250), (b, 7100)):
                    s.sendall(frame(dict(radio="ICOM", model_code=""), f))
                usb.sendall(bytes.fromhex("55 55 55 55 55 01 80 80"))
                lab.advance(100)
                data = bytearray()
                while len(data) < 371:
                    chunk = usb.recv(371 - len(data))
                    assert chunk
                    data.extend(chunk)
                assert data[:3] == b"\xaa" * 3 and (
                    sum(data[7:-2]) & 65535
                ) == int.from_bytes(data[-2:], "little")
            assert (r.g.get(41), r.g.get(108)) == (i, (14250, 7100)[i]), (
                name,
                i,
                r.g.get(41),
                r.g.get(108),
            )
        a.close()
        lab.advance(10)
        assert send("poll")["tcp"] == {"CAT1": False, "CAT2": True, "USB": True}
        assert r.pickup.external == {0}
        send("unload")
        assert lab.tcp is None
    return name


if __name__ == "__main__":
    with ProcessPoolExecutor(6) as pool:
        for name in pool.map(check, [x["name"] for x in catalog()]):
            print("PASS", name, flush=True)

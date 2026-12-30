"""Exercise the rear panel with a matched AUTO pair per profile."""
import json
import socket
from concurrent.futures import ProcessPoolExecutor
from contextlib import ExitStack
from unittest.mock import patch
from web_pickup_trials import operating, catalog


def trial(name):
    lab, send, r = operating(name)
    with ExitStack() as stack:
        with patch(
            "web_lab.endpoints",
            return_value=dict.fromkeys(
                ["REMOTE", "ANT", "CAT1", "CAT2", "IO", "AUX"], 0
            ),
        ):
            send("tcp", enabled=True, rear=True, remote=True)
        stack.callback(lab.close_tcp)
        sockets = {
            k: stack.enter_context(
                socket.create_connection(("127.0.0.1", port), timeout=1)
            )
            for k, port in lab.tcp.addresses().items()
        }

        def ask(name="IO", op="get", **fields):
            s = sockets[name]
            s.sendall(json.dumps(dict(op=op, **fields)).encode() + b"\n")
            lab.advance(10)
            return json.loads(s.recv(4096))

        sockets["REMOTE"].sendall(bytes.fromhex("5555555555018080"))
        lab.advance(200)
        with sockets["REMOTE"].makefile("rb") as remote:
            assert remote.read(371)[:3] == b"\xaa" * 3
        assert "error" in ask("AUX", "release")
        assert ask("AUX")["ptt"] == 0
        tx = dict(op="set", radio=1, ptt=True, frequency_hz=7140000)
        assert ask(**tx, power_w=0)["ptt"] == 1
        lab.advance(350)
        state = ask()
        assert state["permit"] == 1, state
        ask(**tx, power_w=5)
        lab.advance(100)
        state = ask()
        assert state["drive_w"] > 0, state
        sockets["IO"].close()
        lab.advance(15)
        assert not r.ptt and not r.plant.drive.enabled
    return name


if __name__ == "__main__":
    with ProcessPoolExecutor(6) as pool:
        for name in pool.map(trial, [x["name"] for x in catalog()]):
            print("PASS", name, flush=True)

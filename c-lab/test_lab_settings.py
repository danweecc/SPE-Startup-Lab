"""Loopback integration test with a user-supplied original virtual peer."""

import os
import sys
import tempfile
from pathlib import Path
from threading import Event, Thread

from settings import catalog, create, defaults, transaction
from settings_lab import Client, Pair, Server, build, jobs, receive, serve


def test(job, path):
    i = job[0]
    create(path, i, defaults(i))
    pair = Pair(None if sys.argv[-1] == "--replacement" else job, path)
    server = Server(0, True)
    from dashboard import Web
    import json
    from urllib.request import Request, urlopen

    web = Web(0)
    origin = "http://" + web.host

    def api(action, generation=2, **args):
        req = Request(
            origin + "/settings",
            json.dumps(dict(action=action, generation=generation, **args)).encode(),
            {"Content-Type": "application/json", "Origin": origin},
        )
        with urlopen(req, timeout=25) as response:
            value = json.load(response)
            assert "error" not in value, value
            return value["result"]

    done = Event()
    thread = Thread(target=serve, args=(pair, server, done.is_set, web), daemon=True)
    thread.start()
    try:
        c = Client(server.server.getsockname()[1])
        for cmd, size in [(0x90, 76), (0x80, 371)]:
            c.sock.sendall(bytes([1, 6, 85, 85, 85, 1, cmd, cmd]))
            response = bytearray()
            while len(response) < size:
                tag, n = receive(c.sock, 2)
                body = receive(c.sock, n)
                if tag == 1:
                    response.extend(body)
            assert response[:3] == b"\xaa" * 3 and len(response) == size
            if cmd == 0x90:
                print(response[5:8], flush=True)
                assert sum(response[4:71]) == int.from_bytes(response[71:73], "little")
            else:
                assert sum(response[7:-2]) & 65535 == int.from_bytes(
                    response[-2:], "little"
                )
        assert c.call("show")["build"] == i
        data = c.backup()
        patch = {"set": {"beep": True}, "cat2": {"baud": 19200}}
        assert c.call("preview", patch=patch)["writes"]
        assert transaction(path)[1] == 0
        assert c.call("apply", generation=0, patch=patch)["generation"] == 1
        try:
            c.call("apply", generation=0, patch=patch)
        except ValueError as err:
            assert "stale" in str(err)
        else:
            raise AssertionError("stale preview accepted")
        info = c.upload(data)
        assert info["changes"] == 2
        assert c.call("restore", confirmation=info["confirmation"])["generation"] == 2
        assert transaction(path)[2] == defaults(i)
        assert not api("show")["issues"]
        for key in (17, 17, 16, 17, 17):
            lcd = api("key", key=key)
        assert transaction(path)[1] == 3, lcd
        assert c.call("show")["flags"]["beep"]
        assert api("preview", 3, changes={"0": 0})["writes"]
        api("apply", 3, changes={"0": 0})
        assert transaction(path)[2] == defaults(i)
        # Change input 2 through the C LCD menu, then recover with the browser API.
        import base64

        names = [f["name"] for f in api("show")["fields"]]
        for key in [17] + [16] * names.index("CAT2 BAUD") + [17, 16, 17, 17]:
            lcd = api("key", 4, key=key)
        assert c.call("show")["cat2"]["baud"] == 19200, lcd
        archive = base64.b64encode(data).decode()
        check = api("verify", 5, data=archive)
        api("restore", 5, data=archive, confirmation=check["confirmation"])
        assert transaction(path)[2] == defaults(i)
        c.sock.close()
        print("PASS", job[1])
    finally:
        done.set()
        thread.join(10)
        assert not thread.is_alive()


def single(j):
    with tempfile.TemporaryDirectory() as temp:
        test(j, Path(temp) / str(j[0]))


if __name__ == "__main__":
    os.environ["SPE_FAST"] = "native"
    build(watch=True)
    from concurrent.futures import ProcessPoolExecutor

    with ProcessPoolExecutor(5) as pool:
        inputs = (
            [(i, str(i)) for i in range(len(catalog()))]
            if sys.argv[-1] == "--replacement"
            else jobs(Path(sys.argv[1]))
        )
        list(pool.map(single, inputs))

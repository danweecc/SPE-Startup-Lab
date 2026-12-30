"""Local LAB2 server for replacement CPU1 plus private management frames."""

import argparse
import base64
import json
import os
import socket
import sqlite3
import time
from collections import deque
from pathlib import Path
from types import SimpleNamespace

from settings import SIM, Core, readback, build, choices, guest, summary, transaction

# isort: split
import front_panel
from recovery import LENGTH, pack, restore, verify

from bridge import Bridge, SerialBridges, add_cat_ports, cat_ports
from core_matrix import jobs
from lab import IO
from rx28 import configured


def frames(data):
    for k in range(0, len(data), 255):
        part = data[k : k + 255]
        yield bytes((65 if k + 255 >= len(data) else 64, len(part))) + part


class Pair:
    def __init__(self, job, path):
        self.job = job
        self.path = path
        self.time = 0
        self.write = False
        self.notice = ""
        self.io = SimpleNamespace(online=True, set=lambda *_: None)
        self.board = SimpleNamespace(live=True)
        self.reload()

    def reload(self):
        self.thermal = None
        self.snapshot = transaction(self.path)
        if hasattr(self, "recover_pages"):
            self.snapshot = self.recover_pages(self.path, self.snapshot)
        i, n, data, _ = self.snapshot
        if self.job is not None and self.job[0] != i:
            raise ValueError("wrong package")
        self.m = m = guest(i, data, strict=getattr(self, "strict", False))
        if self.job is None:
            m.c.put(SIM + 244, 1)
        for _ in range(12):
            m.step(18000)
        self.issues = [
            v for bit, v in front_panel.ISSUES.items() if m.c.get(SIM + 224) & bit
        ]
        self.fields = front_panel.fields(self.snapshot)
        front_panel.install(m, self.fields)
        m.c.put(SIM + 228, int(self.write))
        self.serial = bool(m.c.get(SIM + 152))
        if self.job is None:
            if getattr(self, "strict", False):
                from strict_peer import create_peer

                m.pot_bus = True
                self.p = create_peer(i)
                m.c.put(SIM + 1015 * 4, 0x10021)
            else:
                self.p = Core(readback("2watch"), 1, 0)
            if not self.p.strict:
                self.p.c.put(SIM + 200, i)
                self.p.c.put(SIM + 204, int((m.c.get(SIM + 192) >> 8 & 255) != 12))
                self.p.c.put(SIM + 192, int(not (m.c.get(SIM + 192) & 255)))
                self.p.c.put(SIM + 244, int(self.serial))
            m.partner = self.p
            self.p.partner = m
        else:
            self.p = configured(self.job).p
            m.partner = SimpleNamespace(spi=deque())
        for _ in range(60 if self.job is None else 4200):
            self.step()

    def candidate(self, m):
        i, n, old = self.snapshot[:3]
        candidate = bytes(m.ee)
        regions = verify(self.snapshot, pack((i, n, candidate)))["regions"]
        if regions["atu_or_upper"] or regions["factory_or_reserved"]:
            raise ValueError("protected")
        return candidate, [row[1] for row in m.changes]

    def supply_watch(self, *, expect_2k=False, failed=False):
        """Configure only the replacement peer, after the virtual rail settles."""
        if self.job is not None:
            raise ValueError("Requires a replacement pair")
        if expect_2k and self.p.c.get(SIM + 204) != 1:
            raise ValueError("No confirmed smaller-board alarm routing")
        if not self.p.strict:
            self.p.c.put(SIM + 959 * 4, int(bool(expect_2k)) | (2 * bool(failed)))

    def send(self, data):
        if self.m.has_work and self.m.dispatch.baud[1]:
            self.m.dispatch.incoming[1].extend(data)
        else:
            self.m.rx[1].extend(data)

    def step(self):
        m, p = self.m, self.p
        if self.job is None:
            if not p.strict and p.c.get(SIM + 950*4) not in (0x53504501,0x53504502) and p.c.get(SIM + 1014*4) != 0x50425244:
                p.adc[2:8] = m.adc[2:8]
            if not p.strict:
                p.c.put(SIM + 248, m.c.get(SIM + 248))
        wire=getattr(self,"wire",None)
        if wire:
            wire.bind(m,p)
            wire.advance(18000,self.ack_stuck)
        m.step(18000)
        p.step(18000)
        if self.job is not None and p.pending is not None:
            if p.c.get(IO + 0x5A00) & 0x8000:
                m.spi.append(p.pending)
                p.spi.clear()
                p.spi.append(m.partner.spi.popleft() if m.partner.spi else 0)
                p.flag(0x81040, 128)
            p.pending = None
        if (
            m.c.get(0x118)
            or (self.job is None and p.c.get(0x118))
            or (m.changes and not self.write)
            or p.changes
        ):
            raise RuntimeError("unexpected permit or persistent write")
        self.time += 0.5
        if self.thermal and self.time % 50 == 0:
            plant, loss, cooling = self.thermal
            plant.heat(0.05, loss, cooling)
            m.adc[5] = min(1023, round(plant.temp * 3))
        event = m.c.get(SIM + 232)
        if event:
            m.c.put(SIM + 232, 0)
            if self.write:
                try:
                    from settings_store import update

                    if event != 1:
                        raise ValueError("Rejected by CPU1")

                    def commit(i, n, data):
                        if (i, n, data) != self.snapshot[:3]:
                            raise ValueError("stale")
                        return self.candidate(m)

                    if hasattr(self, "stage_local"):
                        self.stage_local(self.candidate(m)[0], "SAVED")
                        return
                    update(self.path, commit)
                    self.notice = "SAVED"
                except (ValueError, IndexError, RuntimeError, sqlite3.Error):
                    self.notice = "REJECTED / CHECK SET"
                self.reload()
                self.m.c.put(SIM + 236, 1 if self.notice == "SAVED" else 2)


class Server(Bridge):
    def __init__(self, port, write=False, protected=False):
        super().__init__(port)
        self.write = write
        self.protected = protected
        self.partial = bytearray()
        self.download = None
        self.upload = bytearray()

    def drop(self):
        self.partial.clear()
        self.upload.clear()
        self.download = None
        super().drop()

    def management(self, r, tag, body):
        self.partial.extend(body)
        if len(self.partial) > 32768:
            raise ConnectionError("oversized request")
        if tag == 64:
            return
        try:
            result = self.request(r, json.loads(self.partial))
            response = {"ok": True, "value": result}
        except (
            ValueError,
            TypeError,
            KeyError,
            IndexError,
            RecursionError,
            sqlite3.Error,
            RuntimeError,
        ) as error:
            response = {"ok": False, "error": str(error)[:200]}
        self.partial.clear()
        for frame in frames(json.dumps(response, separators=(",", ":")).encode()):
            self.pending.extend(frame)

    def request(self, r, q):
        if not isinstance(q, dict):
            raise ValueError("expected object")
        action = q["action"]
        snap = transaction(r.path)
        if snap[:3] != r.snapshot[:3]:
            raise ValueError("external update; restart server")
        if action == "show":
            return dict(
                summary(*snap),
                serial=r.serial and not r.issues,
                issues=r.issues,
                writable=self.write,
            )
        if action == "choices":
            return choices(snap[0])
        if action == "preview":
            return summary(*transaction(r.path, q["patch"], True, snap[:3]))
        if action == "backup":
            self.download = pack(snap)
            return LENGTH
        if action == "read":
            off = q["offset"]
            if self.download is None or type(off) != int or not 0 <= off < LENGTH:
                raise ValueError("bad offset")
            return base64.b64encode(self.download[off : off + 8192]).decode()
        if action in ("apply", "restore") and not self.write:
            raise ValueError("start with --write to enable edits")
        if action == "apply":
            if q["generation"] != snap[1]:
                raise ValueError("stale revision")
            if not isinstance(q["patch"], dict):
                raise ValueError("expected patch")
            timed = hasattr(r, "persist")
            result = transaction(r.path, q["patch"], timed, snap[:3])
            if timed:
                r.persist(result[2])
                return summary(*r.snapshot[:3], result[3])
            if result[1] != snap[1]:
                r.reload()
            return summary(*result)
        if action == "begin":
            self.upload.clear()
            return 0
        if action == "append":
            data = base64.b64decode(q["data"], validate=True)
            if (
                q["offset"] != len(self.upload)
                or not 0 < len(data) <= 8192
                or len(self.upload) + len(data) > LENGTH
            ):
                raise ValueError("bad block")
            self.upload.extend(data)
            return len(self.upload)
        if action == "verify":
            return verify(snap, bytes(self.upload))
        if action == "restore":
            result = restore(
                r.path,
                bytes(self.upload),
                q["confirmation"],
                self.protected,
                preview=hasattr(r, "persist"),
            )
            self.upload.clear()
            if hasattr(r, "persist"):
                r.persist(result[2])
                return summary(*r.snapshot)
            r.reload()
            return summary(*result)
        raise ValueError("unknown operation")


def receive(sock, n):
    data = bytearray()
    while len(data) < n:
        piece = sock.recv(n - len(data))
        if not piece:
            raise ConnectionError("LAB disconnected")
        data.extend(piece)
    return bytes(data)


class Client:
    def __init__(self, port=17332):
        self.sock = socket.create_connection(("127.0.0.1", port), timeout=25)
        self.sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.sock.sendall(b"SPELAB2\n")
        if receive(self.sock, 4) != b"LAB2":
            raise ConnectionError("LAB2 required")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.sock.close()

    def call(self, action, **args):
        self.sock.sendall(
            b"".join(frames(json.dumps(dict(action=action, **args)).encode()))
        )
        data = bytearray()
        deadline = time.monotonic() + 30
        while True:
            if time.monotonic() > deadline:
                raise TimeoutError("no management response")
            tag, n = receive(self.sock, 2)
            body = receive(self.sock, n)
            if tag == 4:
                continue
            if tag not in (64, 65) or len(data) > 65536:
                raise ConnectionError("bad reply")
            data.extend(body)
            if tag == 65:
                break
        reply = json.loads(data)
        if not reply["ok"]:
            raise ValueError(reply["error"])
        return reply["value"]

    def backup(self):
        if self.call("backup") != LENGTH:
            raise ValueError("bad backup size")
        data = b"".join(
            base64.b64decode(self.call("read", offset=i), validate=True)
            for i in range(0, LENGTH, 8192)
        )
        from recovery import unpack

        unpack(data)
        return data

    def upload(self, data):
        self.call("begin")
        for off in range(0, len(data), 8192):
            self.call(
                "append",
                offset=off,
                data=base64.b64encode(data[off : off + 8192]).decode(),
            )
        return self.call("verify")


def pair_input(pair, endpoint, data):
    if endpoint=="USB":
        pair.send(data)
        return
    ch=int(endpoint=="CAT1")
    p=pair.p
    if getattr(pair,"clocks",None):
        line=p.serial[ch]
        if len(line.pending)+len(data)>512:raise ConnectionError("CAT wire full")
        line.send(data,line.baud if line.pending else round(line.rate()) or 9600)
    elif getattr(p,"has_work",False) and p.dispatch.baud[ch]:
        wire=p.dispatch.incoming[ch]
        if len(wire)+len(data)>512:raise ConnectionError("CAT wire full")
        wire.extend(data)
    else:
        p.rx[ch].extend(data)
        if hasattr(p,"flag"):p.flag(0x81040 if ch else 0x81030,512 if ch else 1<<27)


def serve(pair, server, stop=lambda: False, web=None, ports=None):
    cats = None
    pair.write = server.write
    pair.m.c.put(SIM + 228, int(server.write))
    try:
        if ports:
            cats=SerialBridges(ports,inject=pair_input)
            print("Radio TCP on loopback", cats.addresses(),flush=True)
        while not stop():
            if web:
                web.poll(pair, server)
            server.poll(pair)
            if cats: cats.poll(pair)
            if server.client and server.cpu is pair.m and server.pos > 65536:
                del pair.m.tx[1][: server.pos]
                server.pos = 0
            pair.step()
            if server.client is None and not (cats and any(x.client for x in cats.links.values())):
                time.sleep(0.0002 if getattr(pair, "enabled", False) else 0.002)
    finally:
        if cats:cats.close()
        server.close()
        if web:
            web.shutdown()
            web.server_close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workspace", type=Path)
    parser.add_argument(
        "package", type=Path, nargs="?", help="Omit to run replacement CPU2"
    )
    parser.add_argument("--port", type=int, default=17332)
    parser.add_argument(
        "--web-port", type=int, default=17333, help="0 disables the local dashboard"
    )
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--protected", action="store_true")
    add_cat_ports(parser)
    a = parser.parse_args()
    os.environ["SPE_FAST"] = "native"
    build(watch=True)
    job = None
    if a.package:
        (job,) = jobs(a.package)
    pair = Pair(job, a.workspace)
    server = Server(a.port, a.write, a.protected)
    print("LAB2 ready on loopback", a.port, flush=True)
    try:
        from dashboard import Web

        web = Web(a.web_port) if a.web_port else None
        if web:
            print("CPU1 editor http://" + web.host, flush=True)
        serve(pair, server, web=web, ports=cat_ports(a))
    except KeyboardInterrupt:
        pass

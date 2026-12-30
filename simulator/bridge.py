"""One loopback client per UART. No outgoing connections or serial devices."""

import os
import socket

PORTS = {"USB": 17332, "CAT1": 17334, "CAT2": 17335}
CHANNELS = {"REMOTE": 1, "ANT": 0, "USB": 1, "CAT1": 1, "CAT2": 0}


class Listener:
    def __init__(self, port):
        self.server = socket.socket()
        try:
            if os.name != "nt":
                # Reopen a recently disabled listener while old sessions drain.
                self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            self.server.bind(("127.0.0.1", port))
            self.server.listen(1)
            self.server.setblocking(False)
        except (OSError, OverflowError):
            self.server.close()
            raise
        self.client = None
        self.pending = bytearray()
        self.incoming = bytearray()
        self.mode = None
        self.last_tick = None
        self.rig = None

    def close(self):
        self.drop()
        self.server.close()


class Bridge(Listener):
    def __init__(self, port, endpoint="USB", inject=None, lines=True):
        self.endpoint = endpoint
        self.channel = CHANNELS[endpoint]
        self.peer = endpoint in ("CAT1", "CAT2")
        self.usb = endpoint == "USB"
        self.inject = inject
        self.lines = lines
        super().__init__(port)

    def deliver(self, r, data):
        if self.inject:
            self.inject(r, self.endpoint, data)
        elif self.endpoint == "REMOTE":
            r.send(data, remote=True)
        elif self.usb:
            r.send(data)
        else:
            r.send(data, self.channel, self.peer)

    def consume(self, r, data):
        if not self.usb:
            # CAT is binary-transparent, even if a radio sends a LAB preamble.
            self.deliver(r, data)
            return
        self.incoming.extend(data)
        b = self.incoming
        if self.mode is None:
            magic = b"SPELAB2\n" if b.startswith(b"SPELAB2") else b"SPELAB1\n"
            if len(b) < len(magic) and magic.startswith(b):
                return
            if b.startswith(magic):
                del b[: len(magic)]
                self.mode = "clock" if magic == b"SPELAB2\n" else "lab"
                self.pending.extend(magic[3:7])
            else:
                self.mode = "raw"
        if self.mode == "raw":
            if b:
                self.deliver(r, bytes(b))
            b.clear()
            return
        while len(b) >= 2:
            tag, n = b[:2]
            if len(b) < n + 2:
                return
            body = bytes(b[2 : n + 2])
            del b[: n + 2]
            if tag == 1:
                if r.board.live:
                    self.deliver(r, body)
            elif (
                tag in (64, 65) and self.mode == "clock" and hasattr(self, "management")
            ):
                self.management(r, tag, body)
            elif tag in (2, 3) and body in (b"\0", b"\1"):
                if self.lines:
                    r.io.set(tag, bool(body[0]))
            else:
                raise ConnectionError("bad LAB frame")

    def poll(self, r):
        if not self.client:
            try:
                self.client, _ = self.server.accept()
            except (BlockingIOError, ConnectionAbortedError, ConnectionResetError):
                return
            self.client.setblocking(False)
            self.client.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            self.rig = r
            self.cpu = r.p if self.peer else r.m
            self.pos = len(self.cpu.tx[self.channel])
        cpu = r.p if self.peer else r.m
        if cpu is not self.cpu:
            self.cpu = cpu
            self.pos = 0
            if self.mode != "clock":
                self.pending.clear()
        if (self.usb and not r.io.online) or (
            not r.board.live and (not self.usb or self.mode == "raw")
        ):
            self.drop()
            return
        try:
            if len(cpu.rx[self.channel]) < 8:
                try:
                    data = self.client.recv(4096 if hasattr(self, "management") else 16)
                except BlockingIOError:
                    data = None
                if data == b"":
                    self.drop()
                    return
                if data:
                    self.consume(r, data)
            stream = cpu.tx[self.channel]
            if self.pos > len(stream):
                self.pos = 0
            uart = stream[self.pos :]
            if self.mode == "clock":
                now = round(r.time * 1000)
                if self.last_tick is not None and now < self.last_tick:
                    raise ConnectionError("simulation restarted")
                # A tick is never inserted into the guest's UART stream.
                if self.last_tick is None or now - self.last_tick >= 5000 or uart:
                    self.pending.extend(bytes((4, 8)) + now.to_bytes(8, "little"))
                    self.last_tick = now
                for i in range(0, len(uart), 255):
                    chunk = uart[i : i + 255]
                    self.pending.extend((1, len(chunk)))
                    self.pending.extend(chunk)
            else:
                self.pending.extend(uart)
            if len(self.pending) > 65536:
                raise ConnectionError("UART client stalled")
            self.pos = len(stream)
            if self.pending:
                n = self.client.send(self.pending)
                del self.pending[:n]
        except BlockingIOError:
            pass
        except OSError:
            self.drop()

    def drop(self):
        if self.client:
            self.client.close()
        if self.lines and self.rig and self.mode in ("lab", "clock"):
            for line in (2, 3):
                self.rig.io.set(line, False)
        self.last_tick = None
        self.rig = None
        self.mode = None
        self.incoming.clear()
        self.client = None
        self.pending.clear()


class SerialBridges:
    """One loopback listener per UART, all serviced on the same simulation thread."""

    def __init__(self, ports=None, *, inject=None, lines=True):
        if ports and ports.get("REMOTE") is not None and ports.get("USB") is not None:
            raise ValueError("USB and REMOTE share CPU1 UART2")
        self.links = {}
        for name, port in (PORTS if ports is None else ports).items():
            if port is None:
                continue
            try:
                if name in ("IO", "AUX"):
                    from rear import SignalBridge

                    self.links[name] = SignalBridge(port, name)
                else:
                    self.links[name] = Bridge(port, name, inject, lines)
            except (OSError, OverflowError, KeyError) as exc:
                self.close()
                raise OSError(f"Cannot open {name} on 127.0.0.1:{port}: {exc}") from exc

    def addresses(self):
        return {name: link.server.getsockname()[1] for name, link in self.links.items()}

    def poll(self, rig):
        for link in self.links.values():
            link.poll(rig)

    def drop(self):
        for link in self.links.values():
            link.drop()

    def close(self):
        for link in self.links.values():
            link.close()


def add_cat_ports(parser):
    for name in ("CAT1", "CAT2"):
        parser.add_argument(
            "--" + name.lower() + "-port",
            type=int,
            default=PORTS[name],
            help=f"Raw {name} loopback port. Set to 0 to disable.",
        )


def cat_ports(args):
    return {"CAT1": args.cat1_port or None, "CAT2": args.cat2_port or None}

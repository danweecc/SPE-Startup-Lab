"""Bounded offline command queues over the virtual Radio. Never opens a port."""

import re
from collections import deque

from radio_transaction import MODELS


class Wire:
    def __init__(self, radio, baud=9600, latency=8):
        if baud <= 0 or latency < 0:
            raise ValueError()
        self.radio = radio
        self.buffers = {}
        self.queue = deque()
        self.responses = {}
        self.owner = None
        self.baud = baud
        self.latency = latency
        self.now = self.tail = self.reply_tail = 0
        self.errors = 0
        self.discard = set()

    def parse(self, frame):
        n = self.radio.name
        if n == MODELS[0]:
            if not frame.startswith(bytes.fromhex("fefe94e0")):
                raise ValueError()
            s = frame[4:-1].hex()
            if re.fullmatch("140a[0-9]{4}", s) and int(s[4:]) <= 255:
                return "power", int(s[4:])
            return {
                "140a": ("power", None),
                "04": ("mode", None),
                "0601": ("mode", "USB"),
                "0602": ("mode", "AM"),
                "1c00": ("tx", None),
                "1c0001": ("tx", True),
                "1c0000": ("tx", False),
            }[s]
        s = frame[:-1].decode("ascii")
        if n == MODELS[3]:
            # Lab protocol only. Flex host API semantics, no native wire claim.
            if s in ("TUNE ON", "TUNE OFF"):
                return "tx", s == "TUNE ON"
            if s == "TUNE?":
                return "tx", None
            if s == "POWER?":
                return "tune", None
            if re.fullmatch("POWER [0-9]{1,3}", s) and int(s[6:]) <= 100:
                return "tune", int(s[6:])
            raise ValueError()
        if s == "PC":
            return "power", None
        if re.fullmatch("PC[0-9]{3}", s) and int(s[2:]) <= 100:
            return "power", int(s[2:])
        if n == MODELS[2]:
            return {"TX2": ("tx", True), "RX": ("tx", False)}[s]
        return {
            "TX": ("tx", None),
            "TX1": ("tx", True),
            "TX0": ("tx", False),
            "MD0": ("mode", None),
            "MD02": ("mode", "USB"),
            "MD05": ("mode", "AM"),
        }[s]

    def wire_ms(self, b):
        return len(b) * 10000 / self.baud

    def feed(self, client, data):
        if not self.radio.online:
            return
        if client not in self.buffers:
            if len(self.buffers) >= 8:
                raise BufferError()
            self.buffers[client] = bytearray()
            self.responses[client] = deque()
        buf = self.buffers[client]
        end = {MODELS[0]: 253, MODELS[3]: 10}.get(self.radio.name, 59)
        for byte in data:
            self.tail = max(self.now, self.tail) + 10000 / self.baud
            if client not in self.discard:
                buf.append(byte)
            if len(buf) > 64:
                self.discard.add(client)
            if byte != end:
                continue
            try:
                if client in self.discard or len(self.queue) >= 32:
                    raise ValueError()
                k, v = self.parse(bytes(buf))
                self.queue.append((self.tail + self.latency, client, k, v))
            except (KeyError, ValueError):
                self.errors += 1
            buf.clear()
            self.discard.discard(client)

    def disconnect(self):
        self.radio.online = False
        self.radio.pending = None
        self.queue.clear()
        self.buffers.clear()
        self.responses.clear()
        self.discard.clear()
        self.tail = self.reply_tail = self.now

    def advance(self, ms):
        if ms < 0:
            raise ValueError()
        a = self.radio
        self.now += ms
        if not a.online:
            self.disconnect()
            return
        while self.queue and self.queue[0][0] <= self.now:
            at, client, k, v = self.queue.popleft()
            if v is not None and (
                a.manual
                or a.reject
                or (a.keyed and (self.owner != client or k != "tx"))
                or (k == "tx" and v and a.pending)
            ):
                self.errors += 1
                continue
            if v is not None:
                if k == "tx":
                    if v and not a.keyed:
                        a.starts += 1
                    a.keyed = v
                    self.owner = client if v else None
                else:
                    a.state[k] = v
            result = (2 if a.manual else int(a.keyed)) if k == "tx" else a.state[k]
            if a.name == MODELS[3]:
                reply = f"{int(result)}\n".encode()
            else:
                _, s = a.frame(k, v, result)
                if a.name == MODELS[2] and v is not None:
                    s = ""
                reply = bytes.fromhex(s) if a.name == MODELS[0] else s.encode()
            if len(self.responses[client]) + len(reply) > 1024:
                self.errors += 1
                continue
            self.reply_tail = max(at, self.reply_tail)
            for b in reply:
                self.reply_tail += 10000 / self.baud
                self.responses[client].append((self.reply_tail, b))

    def read(self, client, size=64):
        out = bytearray()
        q = self.responses.get(client)
        while q and q[0][0] <= self.now and len(out) < size:
            out.append(q.popleft()[1])
        return bytes(out)

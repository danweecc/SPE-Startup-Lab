"""Loopback virtual cables. One JSON object per line, on the simulator thread."""

import json
import socket
import time
from bridge import Listener, PORTS
from board_profiles import auxiliary


def endpoints(rear=False, remote=False):
    ports = dict(PORTS)
    if remote:
        ports.pop("USB")
        ports["REMOTE"] = 17336
    if rear:
        ports.update(ANT=17337, IO=17338, AUX=17339)
    return ports


def signals(r):
    bus = getattr(r.p, "i2c", None)
    chip = bus.chips.get(33) if bus else None
    aux = None
    if chip is not None and not any(chip.reg[:2]):
        aux = dict(word=chip.word, **auxiliary(chip.word))
    mask = r.p.lines.get(1, 0) >> 14 & 3
    front = getattr(r.board, "front", None)
    return dict(
        ms=r.time,
        live=r.board.live,
        ptt=r.ptt,
        remote_on=r.io.level[4:6],
        permit=mask if mask in (1, 2) else 0,
        rb15_14=mask,
        alc_enabled=(~r.m.lines.get(6, 3)) & 3,
        alc_v=front.radio.volts if front else None,
        drive_w=front.actual if front else None,
        antenna=r.plant.loads.route,
        aux=aux,
        rg13=(r.m.lines.get(6, 0) >> 13) & 1,
    )


class SignalBridge(Listener):
    def __init__(self, port, name):
        super().__init__(port)
        self.endpoint = name
        self.owns = False
        self.remote = {}
        self.busy = False
        self.deadline = 0

    def release(self):
        r = self.rig
        if self.owns:
            r.plant.drive.enabled = False
            r.setptt(0)
            r.board.front.ramp_w = 0.0
            if getattr(r, "pickup", None):
                r.pickup.cut()
            self.owns = False
        for line, old in self.remote.items():
            r.io.set(line, old)
        self.remote.clear()

    def request(self, r, msg):
        if not isinstance(msg, dict):
            raise ValueError("Expected an object")
        if msg == {"op": "get"}:
            self.deadline = time.monotonic() + 2
            return signals(r)
        if self.endpoint == "AUX":
            raise ValueError("Read only")
        if msg == {"op": "release"}:
            self.release()
            return signals(r)
        port = msg.get("radio")
        if type(port) != int or port not in (1, 2):
            raise ValueError("Expected radio 1 or 2")
        if msg.get("op") == "remote" and set(msg) == {"op", "radio", "on"}:
            if type(msg["on"]) != bool or hasattr(r, "g"):
                raise ValueError("Boolean remote on stock only")
            line = port + 3
            self.remote.setdefault(line, r.io.level[line])
            r.board.schematic = True
            r.io.set(line, msg["on"])
        else:
            fields = {"op", "radio", "power_w", "frequency_hz", "alc", "ptt"}
            if (
                msg.get("op") != "set"
                or set(msg) - fields
                or msg.get("ptt") is not True
                or not r.board.live
            ):
                raise ValueError("Expected set with PTT true on a powered rig")
            hz, w, alc = (
                msg.get("frequency_hz"),
                msg.get("power_w"),
                msg.get("alc", True),
            )
            if (
                type(hz) != int
                or not 1000000 <= hz <= 60000000
                or type(w) not in (float, int)
                or not 0 <= w <= 400
                or type(alc) != bool
            ):
                raise ValueError("Invalid frequency, watts or ALC")
            d = r.plant.drive
            if self.owns and (port != d.port or hz != round(d.khz * 1000)):
                raise ValueError("Release before changing frequency or input")
            if not self.owns:
                if self.busy or r.ptt or d.enabled:
                    raise ValueError("Generator busy")
                if getattr(r, "pickup", None):
                    r.pickup.prepare(r)
            self.owns = True
            d.port, d.khz, d.power, d.enabled = port, hz / 1000, w, w > 0
            r.board.front.configure(alc, 0)
            r.setptt(port)
        self.deadline = time.monotonic() + 2
        return signals(r)

    def poll(self, r):
        try:
            if self.client is None:
                self.client, _ = self.server.accept()
                self.client.setblocking(False)
                self.client.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
                self.rig = r
            if (
                self.rig is not r
                or ((self.owns or self.remote) and time.monotonic() > self.deadline)
                or (self.owns and (not r.board.live or not r.ptt))
            ):
                self.drop()
                return
            if self.pending:
                del self.pending[: self.client.send(self.pending)]
                return
            if b"\n" not in self.incoming:
                block = self.client.recv(4096 - len(self.incoming))
                if not block:
                    self.drop()
                    return
                self.incoming.extend(block)
                if b"\n" not in self.incoming:
                    if len(self.incoming) >= 4096:
                        self.drop()
                    return
            line, _, rest = self.incoming.partition(b"\n")
            self.incoming = rest
            try:
                answer = self.request(r, json.loads(line))
            except (ValueError, RecursionError):
                self.release()
                answer = {"error": "Invalid or unavailable operation"}
            self.pending.extend(json.dumps(answer, allow_nan=False).encode() + b"\n")
        except BlockingIOError:
            pass
        except OSError:
            self.drop()

    def drop(self):
        self.release()
        if self.client:
            self.client.close()
        self.client = self.rig = None
        self.pending.clear()
        self.incoming.clear()

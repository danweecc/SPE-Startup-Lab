"""Offline radio state machines. No transport or real PTT access."""

from collections import deque

MODELS = ("IC-7300", "FTDX10", "TS-590SG", "Flex-host")


class Radio:
    def __init__(self, name):
        if name not in MODELS:
            raise ValueError(name)
        self.name = name
        self.preset = name in MODELS[2:]
        self.state = dict(
            mode="USB",
            power=180 if name == MODELS[0] else 70,
            tune=5 if name == MODELS[2] else 12,
        )
        self.goal = (
            ({} if name == MODELS[2] else {"tune": 5})
            if self.preset
            else {"power": 13 if name == MODELS[0] else 5, "mode": "AM"}
        )
        self.online = True
        self.manual = self.keyed = False
        self.log = []
        self.pending = None
        self.starts = 0
        self.delay = 20  # half-ms ticks, aggregate transaction time
        self.reject = False

    @property
    def watts(self):
        if self.manual:
            return 10
        if not self.keyed:
            return 0
        if self.preset:
            return self.state["tune"]
        if self.state["mode"] != "AM":
            return 0
        return (
            round(self.state["power"] * 100 / 255)
            if self.name == MODELS[0]
            else self.state["power"]
        )

    def frame(self, k, v, reply):
        # Command examples in the event log. Local observations have no wire frame.
        read = v is None
        n = self.name
        if n == MODELS[0]:

            def body(x):
                if k == "power":
                    return "140A" + ("" if x is None else f"{x:04d}")
                if k == "mode":
                    return ("04" if read else "06") + (
                        "" if x is None else {"AM": "02", "USB": "01"}[x]
                    )
                return "1C00" + ("" if x is None else f"{int(x):02d}")

            return "FEFE94E0" + body(v) + "FD", "FEFEE094" + (
                body(reply) if read else "FB"
            ) + "FD"
        if n == MODELS[1]:

            def ascii_frame(x):
                if k == "mode":
                    return (
                        "MD0" + ("" if x is None else {"AM": "5", "USB": "2"}[x]) + ";"
                    )
                if k == "power":
                    return "PC" + ("" if x is None else f"{x:03d}") + ";"
                return "TX" + ("" if x is None else str(int(x))) + ";"

            return ascii_frame(v), ascii_frame(reply) if read else ""
        if n == MODELS[2]:
            if k == "tx" and not read:
                return ("TX2;" if v else "RX;"), ""
            if k == "power":
                return "PC;", f"PC{reply:03d};"
        return ("host" if self.name == MODELS[3] else "local") + " " + k + " " + str(
            v
        ), str(reply)

    def tick(self):
        if not self.online:
            self.pending = None
        if not self.pending:
            return
        t, k, v = self.pending
        if t > 1:
            self.pending = (t - 1, k, v)
            return
        self.pending = None
        if v is not None and not self.reject:
            if k == "tx":
                self.keyed = v
                self.starts += int(v)
            else:
                self.state[k] = v
        result = (2 if self.manual else int(self.keyed)) if k == "tx" else self.state[k]
        self.log.append(("reject", "") if self.reject else self.frame(k, v, result))
        return k, v, result


class Transaction:
    """One explicit virtual tune. The host calls launch outside the plant callback."""

    def __init__(self, radio):
        self.radio = radio
        self.phase = "idle"
        self.overlap = self.quiet = self.elapsed = 0
        self.seen = False
        self.owns = False
        self.failure = ""
        self.original = {}
        self.changed = {}
        self.queue = deque()

    def begin(self):
        if self.phase != "idle":
            raise RuntimeError(self.phase)
        self.phase = "prepare"
        self.queue.extend(
            (k, None, None)
            for k in ["tx", "power", "mode"] + (["tune"] if self.radio.preset else [])
        )
        for k, v in self.radio.goal.items():
            self.queue.extend([(k, v, v), (k, None, v)])
        self.queue.append(("tx", None, 0))

    def launch(self, r):
        if (
            self.phase != "ready"
            or r.mode != "STANDBY"
            or not self.valid()
            or self.radio.keyed
            or self.quiet < 10
        ):
            raise RuntimeError("not armed")
        from pulse_trials import uart

        self.phase = "running"
        uart(r, 9)

    def valid(self):
        a = self.radio
        return (
            a.online
            and not a.manual
            and all(a.state[k] == v for k, v in a.goal.items())
        )

    def abort(self, reason):
        self.failure = self.failure or reason
        self.radio.pending = None
        self.queue.clear()
        self.phase = "release"

    def step(self, r, dirty):
        a = self.radio
        active = bool(r.get(109))
        gate = bool(r.get(1020))
        if self.phase in ("prepare", "ready", "running", "restore"):
            if not a.online:
                self.abort("link")
            elif a.manual:
                self.abort("manual")
            elif self.phase in ("ready", "running") and not self.valid():
                self.abort("conflict")
            elif (
                self.phase in ("prepare", "ready", "restore", "running")
                and a.keyed
                and not self.owns
            ):
                self.abort("occupied")
        if self.phase == "running":
            self.elapsed += 1
            self.seen |= active
            if (
                (self.seen and not active)
                or self.elapsed > 11000
                or (not self.seen and self.elapsed > 100)
            ):
                self.abort(
                    ""
                    if self.seen and not active and r.mode == "STANDBY"
                    else "controller"
                )
            elif a.pending and a.pending[1:] == ("tx", True) and not gate:
                self.abort("expired")
        # A local operator edit between comparison and delivery wins.
        if (
            a.pending
            and a.pending[1] in self.changed
            and a.pending[2] is not None
            and self.phase == "restore"
            and a.state[a.pending[1]] != self.changed[a.pending[1]]
        ):
            self.abort("conflict")
        if self.phase == "prepare" and a.pending:
            _, field, write = a.pending
            if write is not None and a.state[field] != self.original[field]:
                self.abort("conflict")
        result = a.tick()
        if result and result[0] == "tx" and result[1] is not None:
            if not a.reject:
                self.owns = bool(result[1])
            elif self.phase == "release":
                self.phase = "unresolved"
                self.failure = "release rejected"
            else:
                self.abort("rejected")
        if result and self.phase in ("prepare", "restore"):
            k, v, value = result
            _, _, expected = self.queue.popleft()
            if self.phase == "prepare" and v is None and k != "tx" and expected is None:
                self.original[k] = value
            if self.phase == "prepare" and v is not None and v == value:
                self.changed[k] = value
            if a.reject or (expected is not None and value != expected):
                if self.phase == "restore":
                    self.phase = "unresolved"
                else:
                    self.abort("readback")
        if self.phase in ("prepare", "restore") and not a.pending:
            if self.queue:
                k, v, _ = self.queue[0]
                a.pending = (a.delay, k, v)
            else:
                self.phase = "ready" if self.phase == "prepare" else "done"
        if self.phase == "running" and not a.pending and a.keyed != gate:
            if gate and (dirty or not active or self.quiet < 10):
                self.abort("interlock")
            else:
                a.pending = (a.delay, "tx", gate)
        if self.phase == "release":
            if active:
                r.put(106, 0)
            if a.online and not a.manual and not a.pending:
                if a.keyed and self.owns:
                    a.pending = (a.delay, "tx", False)
                elif not a.keyed and not active and self.quiet >= 10:
                    for k, v in reversed(list(self.changed.items())):
                        if a.state[k] == v:
                            old = self.original[k]
                            self.queue.extend([(k, old, old), (k, None, old)])
                        elif a.state[k] != self.original[k]:
                            self.failure = "conflict"
                    self.phase = "restore"
        self.quiet = 0 if a.watts or dirty else self.quiet + 1
        self.overlap += bool(a.watts and dirty)
        return a.watts

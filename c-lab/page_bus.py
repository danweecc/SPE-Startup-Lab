"""Timed virtual EEPROM page port. No host rollback or journal interpretation."""

from collections import Counter
from durable_loader import session
from settings_store import update
from run import SIM

RESERVE = slice(0xC000, 0xE900)
BASE = 262144
PAGE = 64
DMA = 0x6000


def pending(db):
    return (
        db.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='physical_pages'"
        ).fetchone()
        and db.execute("SELECT 1 FROM physical_pages LIMIT 1").fetchone()
    )


def limit_journal(path):
    # Only used during creation of fresh lab workspaces.
    with session(path) as db:
        db.execute("CREATE TABLE emergency(profile INTEGER)")


class Bus:
    def __init__(self, path, profile, revision, hz=400000, program_us=5000):
        self.path = path
        self.profile = profile
        self.revision = revision
        self.hz = hz
        self.program_us = program_us
        self.internal = False
        self.emergency = False
        self.aux = bytearray([255]) * 32768
        self.pending = None
        self.request = None
        self.stats = Counter()
        self.wear = Counter()
        self.trace = []
        self.persisted = False

    def attach(self, m):
        self.m = m
        m.pages = self
        if self.path is None:
            return False
        with session(self.path) as db:
            self.internal = bool(
                db.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='internal_u3'"
                ).fetchone()
            )
            self.emergency = bool(
                db.execute(
                    "SELECT 1 FROM sqlite_master WHERE type='table' AND name='emergency'"
                ).fetchone()
            )
            m.c.put(SIM + 150 * 4, int(self.emergency))
            if self.emergency:
                self.aux = bytearray([255]) * 128
            if self.internal:
                if self.emergency:
                    raise ValueError("conflicting journal modes")
                self.aux = memoryview(m.ee)[RESERVE]
            if not pending(db):
                return False
            for i, n, a, data in db.execute("SELECT * FROM physical_pages"):
                if (i, n) != (self.profile, self.revision) or len(data) != 64 or a % 64:
                    raise ValueError("incompatible physical pages")
                buf, k = self.loc(a)
                buf[k : k + 64] = data
                self.persisted = True
        return True

    def loc(self, a):
        if self.internal and (RESERVE.start <= a < RESERVE.stop or 131072 <= a < BASE):
            raise ValueError("reserved or absent page")
        if not 0 <= a < BASE + len(self.aux) or (self.emergency and 131072 <= a < BASE):
            raise ValueError("EEPROM outside chip")
        return (self.aux, a - BASE) if a >= BASE else (self.m.ee, a)

    def program(self, address, data):
        buf, k = self.loc(address)
        off = k & 63
        base = k - off
        page = bytearray(buf[base : base + 64])
        for j, v in enumerate(data):
            page[(off + j) & 63] = v
        a = address & ~63
        if self.path is not None:
            with session(self.path) as db:
                if (
                    db.execute("SELECT max(generation) FROM watch").fetchone()[0]
                    != self.revision
                ):
                    raise ValueError("stale EEPROM")
                db.execute(
                    "CREATE TABLE IF NOT EXISTS physical_pages(build,revision,address INTEGER PRIMARY KEY,data BLOB)"
                )
                db.execute(
                    "INSERT OR REPLACE INTO physical_pages VALUES(?,?,?,?)",
                    (self.profile, self.revision, a, bytes(page)),
                )
            self.persisted = True
        buf[base : base + 64] = page
        self.wear[a] += 1
        self.trace.append((self.m.now, a, bytes(page)))
        self.stats["journal" if a >= BASE else "target"] += 1

    def cut(self, prefix=0):
        if self.pending and prefix:
            _, a, data = self.pending
            self.program(a, data[:prefix])
        self.request = self.pending = None

    def power_loss(self, seed=0):
        """Interrupt one 64-byte write at the current simulated clock.
        Before STOP there is no programming. During tWR a reproducible
        subset of bits reaches its intended value. Never touch other pages.
        """
        import random
        count = 0
        if self.pending:
            due, address, data = self.pending
            span = 36 * self.program_us
            elapsed = max(0, min(span, span + self.m.now - due))
            count = 512 * elapsed // span if span else 512
            if len(data) != PAGE or address % PAGE:
                raise ValueError("expected aligned page")
            if count:
                buf, k = self.loc(address)
                image = bytearray(buf[k:k+PAGE])
                order = list(range(512))
                random.Random(seed).shuffle(order)
                for bit in order[:count]:
                    i, b = divmod(bit, 8)
                    image[i] ^= (image[i] ^ data[i]) & (1 << b)
                self.program(address, image)
        self.cut()
        return count

    def tick(self):
        m = self.m
        now = m.now
        if self.pending and now >= self.pending[0]:
            _, a, data = self.pending
            self.program(a, data)
            self.pending = None
        reg = SIM + 141 * 4
        if not self.request:
            op = m.c.get(reg)
            if op not in (1, 2, 3):
                return
            a = m.c.get(reg - 4)
            if (
                a % 64
                or a >= BASE + len(self.aux)
                or ((self.emergency or self.internal) and 131072 <= a < BASE)
                or (self.internal and RESERVE.start <= a < RESERVE.stop)
            ):
                m.c.put(reg, 6)
                return
            octets = {1: 68, 2: 67, 3: 1}[op]
            delay = (9 * octets * 36000000 + self.hz - 1) // self.hz
            self.request = (now + delay, op, a)
            return
        due, op, a = self.request
        if now < due:
            return
        self.request = None
        if self.pending or m.ee_absent:
            self.stats["nack"] += 1
            m.c.put(reg, 5 if op == 3 else 6)
            return
        if op == 2:
            self.pending = (now + 36 * self.program_us, a, bytes(m.u.mem_read(DMA, 64)))
        elif op == 1:
            buf, k = self.loc(a)
            m.u.mem_write(DMA, bytes(buf[k : k + 64]))
            self.stats["reads"] += 1
        else:
            self.stats["ack"] += 1
        m.c.put(reg, 4)

    def publish(self, image):
        def editor(i, n, old):
            if (i, n) != (self.profile, self.revision):
                raise ValueError("stale page transaction")
            return bytes(image), []

        result = update(self.path, editor, publish_pages=True)
        self.revision = result[1]
        self.persisted = False
        return result


def boot(path, snapshot, *, stimulus=None):
    from settings import guest

    i, n, data = snapshot[:3]
    with session(path) as db:
        if not pending(db):
            return snapshot
    m = guest(i, data)
    m.adc[0] = 0  # the generic guest starts with a synthetic 75-count forward sample
    bus = Bus(path, i, n)
    bus.attach(m)
    m.c.put(SIM + 132 * 4, n)
    m.c.put(SIM + 139 * 4, 1)
    for tick in range(16000):
        if stimulus:
            stimulus(m, bus, tick)
        bus.tick()
        m.step(18000)
        state = m.c.get(SIM + 139 * 4)
        if state == 2:
            return bus.publish(m.ee)
        if state == 3:
            break
    raise RuntimeError(
        "CPU1 recovery failed. Physical pages retained, startup inhibited."
    )

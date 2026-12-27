import unittest
from types import SimpleNamespace

from radio_transaction import MODELS, Radio, Transaction
from radio_wire import Wire


class WireTests(unittest.TestCase):
    def test_fragment(self):
        for n, cmd, resp in [
            (0, bytes.fromhex("fefe94e0140afd"), bytes.fromhex("fefee094140a0180fd")),
            (1, b"PC;", b"PC070;"),
            (2, b"PC;", b"PC070;"),
            (3, b"POWER?\n", b"12\n"),
        ]:
            w = Wire(Radio(MODELS[n]))
            for b in cmd:
                w.feed("a", bytes([b]))
            w.advance(1)
            self.assertEqual(w.read("a"), b"")
            w.advance(100)
            self.assertEqual(b"".join(w.read("a", 1) for i in resp), resp)

    def test_compete(self):
        for n, on, off in [
            (0, bytes.fromhex("fefe94e01c0001fd"), bytes.fromhex("fefe94e01c0000fd")),
            (1, b"TX1;", b"TX0;"),
            (2, b"TX2;", b"RX;"),
            (3, b"TUNE ON\n", b"TUNE OFF\n"),
        ]:
            a = Radio(MODELS[n])
            w = Wire(a)
            w.feed("a", on)
            w.feed("b", off)
            w.advance(90)
            self.assertTrue(a.keyed)
            self.assertEqual(w.errors, 1)
            w.feed("a", off)
            w.advance(90)
            self.assertFalse(a.keyed)
            w.feed("a", on)
            w.disconnect()
            a.online = True
            w.advance(100)
            self.assertFalse(a.keyed)

    def test_recovery(self):
        w = Wire(Radio(MODELS[1]))
        w.feed(1, b"X" * 99 + b"TX1;PC999;PC005;PC;")
        w.advance(250)
        self.assertFalse(w.radio.keyed)
        self.assertEqual(w.errors, 2)
        self.assertEqual(w.read(1), b"PC005;")

    def test_conflict(self):
        a = Radio(MODELS[1])
        w = Wire(a)
        q = Transaction(a)
        r = SimpleNamespace(get=lambda _: 0)
        q.begin()
        for t in range(400):
            if t == 70:
                w.feed("other", b"PC033;")
            w.advance(0.5)
            q.step(r, False)
        self.assertEqual(a.state["power"], 33)
        self.assertEqual(q.failure, "conflict")

    def test_competing_watch_client(self):
        from transaction_trials import trial

        self.assertEqual(trial((7, "FTDX10", "wire"))[-1], 0)

    def test_late_ptt_control(self):
        from relay_trials import trial

        row = trial((7, "ptt", 100))
        self.assertEqual(row[-2], "TX")
        self.assertGreater(row[4], 0)
        self.assertEqual(row[5], 0)

    def test_timing(self):
        w = Wire(Radio(MODELS[1]), baud=10000, latency=2)
        w.feed("a", b"PC;")
        w.advance(6)
        self.assertEqual(w.read("a"), b"P")
        w.advance(5)
        self.assertEqual(w.read("a"), b"C070;")

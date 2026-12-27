import unittest
from types import SimpleNamespace

from pa_feedback import transfer
from radio_transaction import MODELS, Radio, Transaction


class TransactionTest(unittest.TestCase):
    def setUp(self):
        self.r = SimpleNamespace(get=lambda _: 0, mode="STANDBY")

    def test_network(self):
        self.assertEqual(transfer(7140, crss=0), 0)
        self.assertGreater(transfer(7140, turns=0.5, crss=0), 0.01)
        for f in (1800, 7140, 14050, 30000):
            for n in (None, 0, 1, -1):
                self.assertTrue(0 < transfer(f, turns=n, mag_uh=1, leak_nh=100) < 1)

    def test_frames(self):
        self.assertEqual(
            Radio(MODELS[0]).frame("power", 13, 13),
            ("FEFE94E0140A0013FD", "FEFEE094FBFD"),
        )
        self.assertEqual(Radio(MODELS[1]).frame("tx", None, 2), ("TX;", "TX2;"))
        self.assertEqual(Radio(MODELS[2]).frame("tx", True, 1)[0], "TX2;")

    def test_edit_before_write(self):
        a = Radio(MODELS[0])
        q = Transaction(a)
        q.begin()
        for i in range(300):
            if a.pending and a.pending[1:] == ("power", 13):
                a.state["power"] = 55
            q.step(self.r, False)
        self.assertEqual(
            (q.failure, q.phase, a.state["power"]), ("conflict", "done", 55)
        )

    def test_other_owner(self):
        a = Radio(MODELS[1])
        a.keyed = True
        q = Transaction(a)
        q.begin()
        for i in range(100):
            q.step(self.r, False)
        self.assertTrue(a.keyed)
        self.assertEqual((q.phase, a.log), ("release", []))

    def test_release_rejected(self):
        a = Radio(MODELS[1])
        q = Transaction(a)
        q.phase = "release"
        q.owns = a.keyed = a.reject = True
        for i in range(100):
            q.step(self.r, False)
        self.assertEqual(q.phase, "unresolved")
        self.assertTrue(a.keyed)

    def test_repeat(self):
        from pulse_trials import (
            Path,
            Pulse,
            TemporaryDirectory,
            Unified,
            VirtualPA,
            catalog,
            new_workspace,
            uart,
        )

        with TemporaryDirectory() as td:
            p = Path(td) / "db"
            new_workspace(p, 7)
            r = Unified(p, True)
            r.frequency(14050)
            r.load = complex(82.8145, 27.4115)
            r.advance(180)
            r.pa = VirtualPA(catalog()[7]["name"], 8, 0.5, 25, supervised=True)
            r.pa.bridge = True
            r.pulse_source = a = Pulse("normal")
            r.advance(80)
            uart(r, 9)
            r.advance(950)
            self.assertEqual(r.snapshot[1], 1)
            before = r.contacts.network
            n = a.count
            r.rf_monitor.events.clear()
            uart(r, 9)
            r.advance(950)
            self.assertEqual(
                (
                    a.count - n,
                    r.mode,
                    r.snapshot[1],
                    r.contacts.network,
                    len(r.rf_monitor.events),
                ),
                (1, "STANDBY", 1, before, 0),
            )

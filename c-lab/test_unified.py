"""Integrated guest and loopback management checks. No physical device access."""

from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event, Thread
import unittest
from unified import Unified, CombinedServer, build, new_workspace, serve, transaction
from continuous_test import uart
from settings_lab import Client


def setUpModule():
    build(watch=True)


class Integration(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "unit.db"
        new_workspace(self.path, 6)
        self.r = r = Unified(self.path, True)
        r.frequency(14050)
        r.advance(110)
        self.assertEqual(r.mode, "STANDBY")

    def test_live(self):
        r = self.r
        uart(r, 9)
        r.advance(100)
        status = uart(r, 0x90)
        self.assertEqual((status[11], status[28:32]), (84, b"0010"))
        uart(r, 0x80)
        r.advance(550)
        self.assertEqual(r.snapshot[1], 1)
        old = r.m.report()["l"]
        r.frequency(14040)
        r.advance(80)
        self.assertEqual(r.info()["slot"], 74)
        r.frequency(14038)
        r.advance(90)
        self.assertEqual(r.info()["slot"], 73)
        r.frequency(14050)
        r.advance(65)
        self.assertEqual(r.info()["slot"], 73)
        r.frequency(14060)
        r.advance(80)
        self.assertEqual((r.info()["slot"], r.m.report()["l"]), (74, old))
        uart(r, 9)
        r.advance(60)
        r.carrier = False
        r.advance(110)
        self.assertEqual(transaction(self.path)[1], 1)
        self.assertEqual(r.mode, "STANDBY")
        self.assertFalse(r.info()["PA"])

    def test_protection(self):
        r = self.r
        uart(r, 9)
        r.advance(100)
        r.m.adc[6] = 200
        r.advance(10)
        self.assertEqual(r.mode, "FAULT")
        self.assertEqual(r.snapshot[1], 0)
        self.assertFalse(r.info()["PA"])
        r.reset()
        r.frequency(7100)
        r.advance(100)
        r.m.port[0] = 0
        r.advance(10)
        self.assertEqual(r.mode, "FAULT")

    def test_link_loss(self):
        from collections import deque
        from types import SimpleNamespace

        r = self.r
        uart(r, 9)
        r.advance(60)
        r.p.partner = SimpleNamespace(spi=deque())
        r.advance(20)
        self.assertEqual((r.mode, r.snapshot[1]), ("FAULT", 0))
        self.assertFalse(r.info()["PA"])

    def test_readonly(self):
        r = Unified(self.path, False)
        r.frequency(7100)
        r.advance(150)
        uart(r, 9)
        r.advance(120)
        self.assertEqual((r.mode, r.snapshot[1]), ("STANDBY", 0))
        self.assertFalse(r.m.changes)

    def test_loopback(self):
        r = self.r
        srv = CombinedServer(0, True)
        done = Event()
        t = Thread(target=serve, args=(r, srv, done.is_set), daemon=True)
        t.start()
        try:
            with Client(srv.server.getsockname()[1]) as client:

                def call(action, **kw):
                    return client.call(action, **kw)

                self.assertEqual(call("lab")["mode"], "STANDBY")
                route = dict(scope=0, antenna=1, slot=74)
                self.assertIsNone(call("atu_read", **route)["record"])
                for values in [[128, 10, 0], [1, 1024, 1], [True, 50, 0]]:
                    with self.assertRaises(ValueError):
                        call("atu_store", **route, generation=0, record=values)
                changed = call("atu_store", **route, generation=0, record=[15, 311, 1])
                self.assertEqual(changed["generation"], 1)
                self.assertEqual(call("atu_read", **route)["record"], [15, 311, 1])
                self.assertEqual(r.m.report()["l"], 15)
                with self.assertRaises(ValueError):
                    call("atu_store", **route, generation=0, record=[16, 311, 1])
                call("apply", generation=1, patch={"cat1": {"civ": 75}})
                self.assertEqual(call("show")["generation"], 2)
                self.assertEqual(call("atu_read", **route)["record"], [15, 311, 1])
                call("control", command="operate")
                with self.assertRaises(ValueError):
                    call("atu_store", **route, generation=2, record=[15, 3, 1])
                call("control", command="shutdown")
                self.assertEqual(call("lab")["mode"], "OFF")
                call("control", command="reset")
                self.assertFalse(call("lab")["PA"])
        finally:
            done.set()
            t.join(5)

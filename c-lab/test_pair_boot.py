"""No hardware. Requires compiled watch and strict replacement guests."""
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread, Event
import unittest
from serial_config import Socket
from unified import CombinedServer, serve
from warm_matrix import fixture, query, normal, uart
import boot_client


class BootTest(unittest.TestCase):
    def test_restart(self):
        with TemporaryDirectory() as td:
            normal(7, Path(td)/"lab")

    def test_slow_discharge(self):
        for tau in (1000, 2000):
            with self.subTest(tau=tau), TemporaryDirectory() as td:
                r = fixture(7, Path(td)/"lab")
                r.pa.discharge_ms = tau
                uart(r,13)
                r.advance(350)
                self.assertEqual(r.mode,"OPERATE")
                uart(r,10)
                m,p = r.m,r.p
                r.queue_wake()
                r.advance(1800)
                self.assertEqual((r.m,r.p,r.mode),(m,p,"OFF"))
                self.assertEqual(r.board_status()["mask"],3)
                self.assertGreaterEqual(r.pa.rail,3)
                r.advance(2400)
                if tau==1000:
                    self.assertIsNot(r.m,m)
                    self.assertIsNot(r.p,p)
                    self.assertEqual(r.mode,"HOLD")
                else:
                    self.assertEqual((r.m,r.p,r.mode),(m,p,"FAULT"))
                self.assertEqual(r.board_status()["mask"],3)

    def test_bridge(self):
        with TemporaryDirectory() as td:
            r = fixture(7, Path(td)/"lab")
            before = query(r)
            frame = bytearray(r.m.tx[1])
            r.m.tx[1].clear()
            frame[9] ^= 1
            with self.assertRaisesRegex(ValueError,"CRC"):
                boot_client.decode(frame)
            self.assertEqual(before._replace(flags=0).change(before),"unconfirmed")
            self.assertEqual(before._replace(cpu2=before.cpu2+1).change(before),"CPU2 only")
            srv = CombinedServer(0, True)
            done = Event()
            t = Thread(target=serve, args=(r,srv,done.is_set), daemon=True)
            t.start()
            try:
                client = Socket(srv.server.getsockname()[1])
                try:
                    client.s.settimeout(5)
                    self.assertEqual(boot_client.query(client).change(before),"same")
                finally:
                    client.close()
            finally:
                done.set()
                t.join(5)

import unittest, json, threading
from pathlib import Path
from tempfile import TemporaryDirectory
from unified import Unified, new_workspace, transaction, CombinedServer, serve
from serial_config import Link, Local, Socket, request, crc, select, execute
from serial_stress import frame


class Transfer(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        p = Path(tmp.name) / "config"
        new_workspace(p, 7)
        r = self.r = Unified(p, True)
        r.frequency(14050)
        r.advance(150)
        r.features_on(3)
        self.old = bytes(r.m.ee)
        self.l = Link(Local(r))

    def unchanged(self):
        self.assertEqual(bytes(self.r.m.ee), self.old)
        self.assertEqual(transaction(self.r.path)[:3], (7, 0, self.old))

    def test_bad_frames(self):
        r, l = self.r, self.l
        bad = bytearray(request(2, l.key))
        bad[-1] ^= 1
        self.assertEqual(Local(r)(bad)[5], 1)
        self.assertRaisesRegex(ValueError, "order", l.rpc, 3, 0, b"abc")
        l.rpc(2)
        self.assertRaisesRegex(ValueError, "order", l.rpc, 3, 2, b"abc")
        self.assertRaisesRegex(ValueError, "record", l.rpc, 3, 0, b"\xff" * 60)
        r.features_on(1)
        r.advance(3)
        r.features_on(3)
        self.assertRaisesRegex(ValueError, "order", l.rpc, 3, 0, b"abc")
        r.write = False
        r.put(57, 0)
        self.assertRaisesRegex(ValueError, "denied", l.rpc, 2)
        self.unchanged()

    def stage(self):
        l = self.l
        raw = bytearray(l.read())
        raw[0] ^= 2
        raw[l.fields :] = bytes([123, 40, 65]) * ((len(raw) - l.fields) // 3)
        l.rpc(2)
        for j in range(0, len(raw), 60):
            l.rpc(3, j, raw[j : j + 60])
        self.unchanged()
        return raw

    def test_ptt_mid_commit(self):
        raw = self.stage()
        r, l = self.r, self.l
        r.send(request(4, l.key, len(raw), crc(raw)))
        for _ in range(12000):
            r.step()
            if r.pages.stats["target"]:
                break
        self.assertEqual(r.get(137), 1)
        self.assertNotEqual(bytes(r.m.ee), self.old)
        r.p.port[5] = 0
        for _ in range(12000):
            r.step()
            if not r.get(137):
                break
        self.assertEqual(r.get(137), 0)
        self.unchanged()

    def test_abort_and_stale(self):
        raw = self.stage()
        self.assertRaisesRegex(
            ValueError, "record", self.l.rpc, 4, len(raw), bytes([0, 1])
        )
        self.unchanged()
        self.r.reset("brownout")
        self.r.advance(150)
        self.assertRaisesRegex(ValueError, "stale", self.l.rpc, 2)
        self.unchanged()

    def test_select(self):
        l = self.l
        raw = l.read()
        changed = bytes([9]) * len(raw)
        one = select(l, raw, changed, dict(scope=1, antenna=6, slot=l.slots[-1]))
        self.assertEqual(one, raw[:-3] + bytes([9]) * 3)
        bank = select(l, raw, changed, dict(scope=1, antenna=6))
        self.assertEqual(bank, raw[: -3 * len(l.slots)] + bytes([9]) * 3 * len(l.slots))
        band = select(l, raw, changed, dict(band=20))
        self.assertGreater(band.count(9), raw.count(9))
        self.assertEqual(band[: l.fields], raw[: l.fields])
        self.assertRaises(ValueError, select, l, raw, changed, dict(slot=9999))

    def test_single_memory(self):
        l = self.l
        start = l.size - 3
        self.assertRaisesRegex(ValueError, "record", l.rpc, 2, start - 1, bytes([3, 0]))
        self.assertRaisesRegex(ValueError, "record", l.rpc, 2, start, bytes([4, 0]))
        for record in ([127, 1023, 1], None):
            q = {"memory": dict(scope=1, antenna=6, slot=l.slots[-1], record=record)}
            info = execute(l, dict(q, verb="preview"))
            self.assertEqual(info["atu_changed"], 1)
            execute(l, dict(q, verb="restore", confirmation=info["confirmation"]))
            self.r.advance(80)
            self.assertEqual(json.loads(l.export())["atu"][-1], record)
        self.assertEqual(transaction(self.r.path)[2], self.old)

    def test_socket(self):
        r = self.r
        s = CombinedServer(0, True)
        port = s.server.getsockname()[1]
        done = threading.Event()
        worker = threading.Thread(target=serve, args=(r, s, done.is_set))
        worker.start()
        try:
            sock = Socket(port)
            try:
                l = Link(sock)
                saved = json.loads(l.export())
                for payload in [
                    {"patch": {"set": {"beep": True}}},
                    {"document": saved},
                ]:
                    info = execute(l, dict(payload, verb="preview"))
                    res = execute(
                        l,
                        dict(
                            payload, verb="restore", confirmation=info["confirmation"]
                        ),
                    )
                    self.assertTrue(res["verified"])
                self.assertEqual(transaction(r.path)[2], self.old)
            finally:
                sock.close()
        finally:
            done.set()
            worker.join()

    def test_push(self):
        r = self.r
        first = Local(r)(frame(163))
        self.assertEqual(first[:4], b"SP\x01\x01")
        n = r.get(135)
        r.advance(105)
        self.assertGreater(r.get(135), n)
        r.advance(2)
        Local(r)(frame(164))
        n = r.get(135)
        r.advance(120)
        self.assertEqual(r.get(135), n)

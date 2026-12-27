import unittest, threading, json
from tempfile import TemporaryDirectory
from pathlib import Path
from unified import Unified, new_workspace, transaction, SPANS, CombinedServer, serve
import state_backup as b


class Config(unittest.TestCase):
    def setUp(self):
        td = TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.p = Path(td.name) / "sim"
        new_workspace(self.p, 7)
        self.r = Unified(self.p, True)
        self.r.frequency(14050)
        self.r.advance(160)
        self.s = CombinedServer(0, True)
        self.addCleanup(self.s.close)

    def test_wire(self):
        port = self.s.server.getsockname()[1]
        stop = threading.Event()
        t = threading.Thread(target=serve, args=(self.r, self.s, stop.is_set))
        t.start()
        try:
            f = self.p.with_suffix(".json")
            original = self.r.snapshot[2]
            with b.Client(port) as c:
                self.assertEqual(b.transfer(c, "export", f)["records"], 1848)
                c.call(
                    "apply",
                    generation=self.r.snapshot[1],
                    patch={"cat2": {"baud": 4800}},
                )
                c.call("lab")
                info = b.transfer(c, "preview", f)
                self.assertIn("cat2", info["changed"])
                self.assertTrue(
                    b.transfer(c, "restore", f, info["confirmation"])["verified"]
                )
                self.assertEqual(transaction(self.p)[2], original)
        finally:
            stop.set()
            t.join()

    def test_refuse(self):
        s = self.s
        r = self.r

        def call(action, **q):
            return s.request(r, dict(action="config_" + action, **q))

        call("export")
        s.upload.extend(s.download)
        token = call("preview")["confirmation"]

        def restore():
            call("restore", confirmation=token)

        s.write = False
        self.assertRaises(ValueError, restore)
        s.write = True
        r.p.port[5] = 0
        self.assertRaises(ValueError, restore)
        r.p.port[5] = 4096
        transaction(self.p, {"cat2": {"baud": 4800}})
        self.assertRaises(ValueError, restore)
        r.reload()
        r.advance(120)
        self.assertRaises(ValueError, restore)
        s.upload[12] ^= 1
        self.assertRaises(ValueError, call, "preview")
        doc = json.loads(s.download)
        doc.pop("checksum")
        doc["atu"][0] = [128, 0, 1]
        s.upload[:] = b.encode(dict(doc, checksum=b.digest(doc)))
        self.assertRaises(ValueError, call, "preview")
        self.assertEqual(transaction(self.p)[1], 1)

    def test_fragments(self):
        for c in b"SPELAB3\n":
            self.s.consume(self.r, bytes([c]))
        self.assertEqual(self.s.pending[:4], b"LAB3")
        self.assertEqual(self.r.get(133), 3)

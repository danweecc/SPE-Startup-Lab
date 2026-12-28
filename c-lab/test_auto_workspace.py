import sqlite3
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from auto_workspace import Workspace, SIZE


class Persistence(unittest.TestCase):
    def setUp(self):
        d=TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.folder=d.name
        self.m=SimpleNamespace(ee=bytearray(SIZE),changes=[])
        self.w=Workspace(d.name,7,'fixture')
        self.w.checkpoint(self.m)

    def test_stale_writer(self):
        old=Workspace(self.folder,7,'fixture')
        self.m.ee[7]=255
        self.m.changes.append(7)
        self.w.checkpoint(self.m)
        self.m.ee[7]=1
        with self.assertRaises(RuntimeError):
            old.checkpoint(self.m)
        self.assertEqual(Workspace(self.folder,7,'fixture').image[7],255)

    def test_identity(self):
        with self.assertRaises(ValueError):
            Workspace(self.folder,7,'different')
        self.assertIsNone(Workspace(self.folder,8,'different').image)

    def test_damage(self):
        db=sqlite3.connect(self.w.path)
        self.addCleanup(db.close)
        with db:
            db.execute("UPDATE auto_v1 SET digest='damaged'")
        with self.assertRaises(ValueError):
            Workspace(self.folder,7,'fixture')

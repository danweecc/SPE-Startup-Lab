"""A complete rollback must retain opaque bytes and never clobber a workspace."""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from auto_snapshot import Workspace, catalog, export, restore
from settings import SIZE


class AutoSnapshotTest(unittest.TestCase):
    def test_roundtrip(self):
        image = bytes(range(256)) * (SIZE // 256)
        name = catalog()[0]["name"]
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            dst = folder / "recovered"
            archive = folder / "backup.bin"
            Workspace(folder, 0, name).checkpoint(SimpleNamespace(ee=image, changes=[]))
            digest = export(folder, 0, archive)
            self.assertEqual(restore(archive, dst), digest)
            self.assertEqual(Workspace(dst, 0, name).image, image)
            with self.assertRaises(FileExistsError):
                export(folder, 0, archive)
            with self.assertRaises(FileExistsError):
                restore(archive, folder)
            bad = bytearray(archive.read_bytes())
            bad[-33] ^= 1
            archive.write_bytes(bad)
            with self.assertRaises(ValueError):
                restore(archive, folder / "invalid")
            self.assertFalse((folder / "invalid").exists())
            self.assertEqual(Workspace(folder, 0, name).image, image)

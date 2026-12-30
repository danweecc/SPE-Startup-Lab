"""Faults in the opt-in host checkpoint must not produce a valid restore."""
import json
import tempfile
import sys
import unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "simulator"))
from restart_store import RestartStore


class TestCheckpoint(unittest.TestCase):
    def setUp(self):
        root=tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.path=Path(root.name)/'private'
        self.store=self.open()
        self.store.put(0,0x14914,7)

    def open(self):
        return RestartStore(self.path,0,'bench')

    def test_identity(self):
        for i,rig in [(1,'bench'),(0,'second'),(0,'')]:
            with self.assertRaises(ValueError):
                RestartStore(self.path,i,rig)

    def test_damage(self):
        a,b=json.loads(self.path.read_text())
        a[3]+=1
        self.path.write_text(json.dumps([a,b]))
        with self.assertRaises(ValueError):
            self.open()

    def test_interrupted_save(self):
        with patch('restart_store.os.replace',side_effect=OSError):
            with self.assertRaises(OSError):
                self.store.put(0,0,0)
        self.assertEqual(self.open().words,self.store.words)
        self.assertEqual(self.open().words[0],0x14914)

    def test_independent_slots(self):
        self.store.put(2,0x14810,9)
        self.store.put(4,0x104db,14049,73,0)
        self.store.put(0,0,0)
        self.assertEqual(self.open().words,[0,0,0x14810,9,0x104db,14049,73,0])

    def test_count_persistence(self):
        self.store.save_counters((3,1,2))
        self.store.put(2,0x14810,9)
        saved=self.open()
        self.assertEqual(saved.totals,(3,1,2))
        self.assertEqual(saved.words,self.store.words)
        with self.assertRaises(ValueError):
            saved.save_counters((1,0,0))
        with patch('restart_store.os.replace',side_effect=OSError):
            with self.assertRaises(OSError):
                saved.save_counters((4,1,2))
        self.assertEqual(self.open().totals,(3,1,2))

"""Register semantics and loss of retained state in replacement guests."""
import struct
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from mx_reset import ResetController, ResetRead
from strict_peer import create_peer
from settings import guest, transaction
from unified import new_workspace


class ResetTests(unittest.TestCase):
    def test_arm_and_trigger(self):
        c=ResetController()
        for value in (0,0xaa996655,0x556699aa):
            c.access(0xf230,False,value)
        c.access(0xf618,False,1)
        self.assertTrue(c.armed)
        self.assertFalse(c.triggered)
        c.access(0xf618,True,0)
        self.assertFalse(c.triggered)
        with self.assertRaises(ResetRead):
            c.access(0xf610,True,0)
        self.assertTrue(c.triggered)

    def test_locked(self):
        for keys in [(),(0x556699aa,), (0xaa996655,0,0x556699aa)]:
            c=ResetController()
            for k in keys:
                c.access(0xf230,False,k)
            c.access(0xf618,False,1)
            c.access(0xf610,True,0)
            self.assertFalse(c.armed or c.triggered)

    def test_ram(self):
        with TemporaryDirectory() as td:
            path=Path(td)/"reset"
            new_workspace(path,7)
            image=transaction(path)[2]
            for role in (1,2):
                def boot(record):
                    if role==1:
                        return guest(7,image,strict=True,retained=record)
                    return create_peer(7,retained=record)
                good = struct.pack("<5I",3,4,0xfffffffc,0xfffffffb,0x53575230+role)
                self.assertFalse(boot(good).report()["fault"])
                for data in [bytes(20), bytes([255])*20]+[
                    good[:i]+bytes([good[i]^1])+good[i+1:] for i in range(20)
                ]:
                    with self.subTest(role=role, record=data.hex()):
                        core=boot(data)
                        self.assertTrue(core.report()["fault"]&1)
                        self.assertFalse(core.report()["permit"])
                        self.assertEqual(core.c.get(0x90),0)

"""Negative controls for the virtual-only CPU2 access policy."""

import struct
import unittest

from run import SIM
from strict_peer import create_peer


class Strict(unittest.TestCase):
    def execute(self, operation, slot):
        p = create_peer(7)
        # Two instructions in unused simulator RAM. Address the uncached
        # private page and perform one read or write through the guest CPU.
        p.u.mem_write(0x6000, struct.pack("<II", 0x3C08BF87, operation | (slot * 4)))
        p.u.emu_start(0xA0006000, 0xA0006008, count=2)
        return p

    def test_diagnostic_write(self):
        p = self.execute(0xAD000000, 988)
        self.assertIn(988, p.private_writes)

    def test_reads(self):
        for index in (0, 50, 964, 988, 1023):
            with self.assertRaisesRegex(RuntimeError, f"read slot {index} PC=a0006004"):
                self.execute(0x8D090000, index)

    def test_unknown_write(self):
        with self.assertRaisesRegex(RuntimeError, "write slot 964"):
            self.execute(0xAD000000, 964)

    def test_capture_capacity(self):
        from lab import IO

        p = create_peer(7)
        p.c.put(IO + 0x2000, 0x8083)
        p.c.put(IO + 0x800, 0x8070)
        for ms in range(5):
            p.tach_edge(0, ms)
        self.assertEqual(len(p.capture_queues[0]), 4)
        self.assertEqual(p.c.get(IO + 0x2000) & 24, 24)
        self.assertEqual(p.c.get(SIM + 964 * 4), 0)

    def test_route_timeout_while_keyed(self):
        from collections import deque
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from peer_trials import Unified, VirtualPA, catalog, new_workspace, uart

        class NoRoute(deque):
            def append(self, w):
                if w >> 26 != 59:
                    super().append(w)

        with TemporaryDirectory() as td:
            path = Path(td) / "lab"
            new_workspace(path, 7)
            r = Unified(path, strict=True)
            r.frequency(7100)
            r.advance(120)
            r.pa = VirtualPA(catalog()[7]["name"], 8, 0.5, 25, supervised=True)
            r.peer_board()
            r.advance(60)
            uart(r, 13)
            r.advance(350)
            r.dual_ptt(1, 1, 2)
            r.advance(70)
            self.assertEqual(r.mode, "TX")
            r.m.partner.spi = NoRoute(r.m.partner.spi)
            r.advance(20)
            self.assertEqual(r.board_status()["mask"], 3)
            self.assertNotEqual(r.mode, "TX")

    def test_calibrated_p1_and_reset(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from peer_trials import Unified, new_workspace, uart

        with TemporaryDirectory() as td:
            path = Path(td) / "lab"
            new_workspace(path, 7)
            r = Unified(path, strict=True)
            # Substitute data in the disposable EEPROM only.
            r.m.ee[0x80A3:0x80A6] = bytes([87, 159, 219])
            before = bytes(r.m.ee)
            r.frequency(7100)
            for _ in range(3):
                uart(r, 11)
                r.advance(70)
                self.assertEqual(r.m.pots[1], before[0x80A3 + r.get(118)])
            self.assertEqual(bytes(r.m.ee), before)
            r.reset("brownout")
            self.assertTrue(r.p.strict)
            self.assertFalse(r.p.report()["permit"])

    def test_low_reduction_and_tracking(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from peer_trials import Unified, new_workspace

        for base, trim, expected in ((120, 7, 110), (120, 121, 117), (5, 5, 0)):
            with TemporaryDirectory() as td:
                path = Path(td) / "lab"
                new_workspace(path, 7)
                r = Unified(path, strict=True)
                r.m.ee[0x8061] = base
                r.m.ee[0x80A8] = trim
                before = bytes(r.m.ee)
                r.frequency(7100)
                r.advance(120)
                self.assertEqual(r.m.pots[0], expected)
                r.m.adc[5] = 120
                r.advance(20)
                self.assertEqual(r.m.pots[0], base - (trim if trim <= base else 0))
                self.assertEqual(bytes(r.m.ee), before)

    def test_rf1_overrides_tx(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from peer_trials import Unified, VirtualPA, catalog, new_workspace, uart

        with TemporaryDirectory() as td:
            path = Path(td) / "test"
            new_workspace(path, 7)
            r = Unified(path, strict=True)
            r.frequency(7100)
            r.advance(110)
            r.pa = VirtualPA(catalog()[7]["name"], 8, 0.5, 25, supervised=True)
            r.peer_board()
            r.advance(60)
            uart(r, 13)
            r.advance(350)
            r.dual_ptt(1, 1, 2)
            r.advance(70)
            self.assertGreater(r.pa.output["watts"], 0)
            # Isolate the plant for one tick, keeping the TX indication.
            r.m.lines[5] |= 2
            r.pa.tick(r)
            self.assertEqual(r.mode, "TX")
            self.assertFalse(r.pa.output["bias_request"])
            self.assertFalse(r.pa.output["watts"])

    def test_pot_frame_and_feedback(self):
        from pathlib import Path
        from tempfile import TemporaryDirectory

        from lab import IO
        from peer_trials import Unified, VirtualPA, catalog, new_workspace, uart

        with TemporaryDirectory() as td:
            path = Path(td) / "test"
            new_workspace(path, 7)
            r = Unified(path, strict=True)
            self.assertEqual(r.p.reset_entry, 0xBFC00000)
            self.assertEqual(r.p.c.get(IO + 0x86140) & 1, 0)
            r.frequency(7100)
            r.advance(110)
            r.pa = VirtualPA(catalog()[7]["name"], 8, 0.5, 25, supervised=True)
            r.peer_board()
            r.prefs["alc"] = True
            r.advance(60)
            uart(r, 13)
            r.advance(350)
            self.assertEqual(r.m.pots, [50, 95])
            self.assertIsNone(r.m.pot_pending)
            self.assertTrue(r.m.lines[6] & 4096)
            self.assertEqual(r.pa.output["target_v"], 36)
            r.dual_ptt(1, 1, 2)
            r.advance(70)
            self.assertEqual(r.mode, "TX")
            self.assertGreater(r.pa.output["effective_drive"], 7)
            r.m.pots[0] = 0
            r.pa.drive = 13
            r.advance(50)
            self.assertEqual(r.pa.output["source_drive"], 13)
            self.assertEqual(r.mode, "TX")
            self.assertLess(r.pa.output["effective_drive"], 12.9)
            r.pa.selector.inject("off")
            r.advance(90)
            self.assertEqual(r.mode, "FAULT")
            self.assertEqual(r.pa.output["target_v"], 0)

"""Integration tests with simulated transfer feedback only."""

import unittest

from transfer_stress import (
    Path,
    SimpleNamespace,
    TemporaryDirectory,
    Unified,
    VirtualPA,
    catalog,
    deque,
    new_workspace,
    uart,
)


class Transfer(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        p = Path(temp.name) / "test"
        new_workspace(p, 7)
        self.r = r = Unified(p, True)
        r.frequency(7100)
        r.advance(160)
        r.pa = VirtualPA(catalog()[7]["name"], 0, 0.5, 25, supervised=True)
        r.pa.bridge = True
        r.advance(70)
        r.enable_transfer()
        uart(r, 13)
        r.advance(400)

    def test_sequence(self):
        r = self.r
        r.p.port[5] = 0
        cmd = [0]
        for j in range(220):
            if j == 100:
                r.p.port[5] = 4096
            r.step()
            if r.get(182) != cmd[-1]:
                cmd.append(r.get(182))
            if r.get(992):
                self.assertEqual(r.get(183), 3)
        self.assertEqual(cmd, [0, 1, 3, 1, 0])

    def test_stuck(self):
        r = self.r
        r.transfer.stuck.add("KIN")
        r.p.port[5] = 0
        r.advance(155)
        self.assertEqual(r.mode, "FAULT")
        self.assertFalse(r.get(992))

    def test_early_rf(self):
        r = self.r
        r.pa.drive = 8
        r.p.port[5] = 0
        r.advance(80)
        self.assertEqual(r.mode, "HOLD")
        self.assertFalse(r.get(182))
        r.pa.drive = 0
        r.advance(35)
        self.assertFalse(r.get(992))

    def test_trip(self):
        r = self.r
        r.p.port[5] = 0
        r.advance(55)
        self.assertEqual(r.mode, "TX")
        r.forced = 2
        r.apply_pins()
        r.advance(10)
        self.assertEqual(r.mode, "FAULT")
        self.assertFalse(r.get(992) or r.pa.output["bias"])

    def test_loss_during_transfer(self):
        r = self.r
        r.p.port[5] = 0
        r.advance(8)
        self.assertEqual(r.get(182), 1)
        r.p.partner = SimpleNamespace(spi=deque())
        r.advance(40)
        self.assertEqual(r.mode, "FAULT")
        self.assertFalse(r.get(992))

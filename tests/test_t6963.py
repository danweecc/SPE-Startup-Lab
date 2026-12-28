"""Firmware-free tests for the timed panel and the host transfer harness."""

import unittest
from t6963 import LCD
from lcd_render_bench import FONT, Sender, measure, compare, digits, pack


class TimingTests(unittest.TestCase):
    def test_busy(self):
        d = LCD()
        self.assertEqual(d.status(), 3)
        self.assertTrue(d.write(True, 0xB0))
        self.assertFalse(d.write(False, 55))
        self.assertEqual(d.early, 1)
        self.assertEqual(d.status(), 0)
        d.now = d.ready
        self.assertEqual(d.status(), 8)
        d.write(False, 42)
        self.assertEqual((d.ptr, d.ram[0]), (1, 42))
        d.now = d.ready
        d.write(True, 0xB2)
        d.now = d.ready
        self.assertEqual(d.status(), 3)

    def test_memory(self):
        d = LCD(ram_kib=8)
        measure(d, [(0x1FFF, b"abcd")], True)
        self.assertEqual(d.ram[0:3], b"bcd")
        self.assertEqual(d.ptr, 0x2003)
        d.write(False, 33)
        d.now = d.ready
        d.write(True, 0xC4)
        self.assertEqual((d.ptr, d.ram[3]), (0x2003, 33))

    def test_pages(self):
        d = LCD()
        s = Sender(d)

        def send(cmd, *args):
            for v in args:
                while not s.service(False, v):
                    pass
            while not s.service(True, cmd):
                pass

        send(0x9C)
        measure(
            d, [(0x1C00, bytes([37]) * 8), (3200, bytes([128])), (0, bytes([5]))], False
        )
        self.assertEqual(d.raster(FONT)[0], 37 ^ 63)
        send(0x40, 0, 16)
        self.assertEqual(d.raster(FONT)[0], 63)
        send(0x90)
        self.assertFalse(any(d.raster(FONT)))

    def test_no_wait(self):
        d = LCD()
        d.stuck = True
        s = Sender(d)
        self.assertFalse(s.service(True, 0x84))
        self.assertEqual(d.polls, 2)
        d.now += 1000000
        with self.assertRaises(TimeoutError):
            s.service(True, 0x84)

    def test_render(self):
        self.assertEqual(pack(bytes([255]) * 1920), bytes([63]) * 2560)
        rows = list(compare([("a", digits(1250)), ("b", digits(1251))], 2457600))
        timings = {row["strategy"]: row["us"] for row in rows if row["event"] == "b"}
        self.assertLess(timings["tiles-dirty"], timings["bitmap-dirty"])
        self.assertLess(timings["bitmap-auto"], timings["bitmap-normal"])

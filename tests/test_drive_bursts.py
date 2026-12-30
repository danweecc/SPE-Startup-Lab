"""Firmware-free evidence and isolated controller checks."""
from collections import Counter
import csv
from pathlib import Path
from types import SimpleNamespace as NS
import unittest

from continuous import IO
from drive_analog import crossing
from flash import Flash, PF, stock_catalog
from timed_io import Controller


def records(stem, per_build):
    with (Path(__file__).resolve().parents[1] / 'hardware' / 'response-study' /
          (stem+'.csv')).open() as f:
        data = list(csv.DictReader(f))
    expected = Counter({(str(x['id']), x['name']): per_build for x in stock_catalog()[:38]})  # archived 38-build cohort
    if Counter((x['id'], x['name']) for x in data) != expected:
        raise AssertionError(stem)
    return data


class TestBursts(unittest.TestCase):
    def test_recovery(self):
        cases = records('boundary', 3)
        self.assertEqual(Counter(int(x['clear_ms']) for x in cases),
                         {2:15, 10:66, 40:6, 250:3, 500:24})
        for x in cases:
            trip = int(x['gap_ms']) <= int(x['clear_ms'])
            self.assertEqual(trip, bool(x['fault_ms']))
            self.assertEqual(trip, bool(x['rf1_ms']))

    def test_short_trains(self):
        rows = records('bursts', 9)
        for width, gap, trips in [(40, 0, 38), (40, 10, 33), (40, 11, 11),
                                  (5, 5, 33), (5, 20, 11)]:
            cases = [x for x in rows if int(x['width_ms']) == width and int(x['gap_ms']) == gap]
            self.assertEqual(len(cases), 38)
            self.assertEqual(sum(bool(x['rf1_ms']) for x in cases), trips)
        self.assertFalse(any(int(x['returns_20ms']) for x in rows))

    def test_capture(self):
        rows = records('ic5', 3)
        self.assertEqual(sum(bool(x['samples']) for x in rows), 96)
        for x in rows:
            if x['samples']:
                self.assertEqual(x['samples'], {'25':'100 350 1100', '75':'100 850 1100',
                                                '0':'0 0 0'}[x['timer_percent']])
                self.assertEqual(x['reads'], '420')
                if x['type04_count'] != '0':
                    self.assertEqual(int(x['type04_values']), int(x['timer_percent'])*100)
            else:
                self.assertEqual(x['irq'], '0')

    def test_runtime(self):
        for x in records('runtime', 1):
            for field in ('timed_standby','same_reply','same_eeprom','wdt1','wdt2'):
                self.assertEqual(x[field], '1')
            self.assertEqual(x['timed_bytes'], '371')
            self.assertEqual(x['timed_writes'], x['baseline_writes'])
            self.assertEqual(int(x['lost']) + int(x['rejected']), 0)
            self.assertEqual(bool(int(x['nacks'])), bool(int(x['timed_writes'])))

    def test_analog(self):
        rise, fall, off, on, down, up = crossing(.5, .5)
        self.assertAlmostEqual(rise, 6.93147, places=4)
        self.assertEqual(rise, fall)
        self.assertLess(off, 2)
        self.assertGreater(on, 2)
        self.assertLess(down, up)
        self.assertAlmostEqual(up, 430.5211, places=3)
        self.assertIsNone(crossing(1, .5)[4])

    def fixture(self, cfg):
        memory = {}
        chip = NS(watchdog=0, u=NS(mem_map=lambda *_: None, mem_write=memory.__setitem__),
                  c=NS(put=memory.__setitem__, get=memory.get))
        resets = []
        rt = NS(config=[cfg], rig=NS(time=0), word_ms=1, erase_ms=5, reset=resets.append,
                flash=[Flash(b'boot')])
        return Controller(rt, chip, 0), memory, resets

    def test_opt_in_reset(self):
        ctl, memory, resets = self.fixture(0)
        self.assertFalse(ctl.access(0xf618, False, 1))
        ctl.runtime.software_reset = True
        ctl.runtime.reset = lambda side, cause: resets.append((side, cause))
        for keys in ((), (0x556699aa,), (0xaa996655, 0, 0x556699aa)):
            for key in keys:
                ctl.access(0xf230, False, key)
            ctl.access(0xf618, False, 1)
            ctl.access(0xf610, True, 0)
            self.assertFalse(ctl.reset_requested)
        for key in (0, 0xaa996655, 0x556699aa):
            ctl.access(0xf230, False, key)
        ctl.access(0xf618, False, 1)
        ctl.advance(0)
        self.assertFalse(resets)
        ctl.access(0xf610, True, 0)
        self.assertEqual(memory[IO+0xf610], 1)
        self.assertFalse(resets)
        ctl.advance(1)
        self.assertEqual(resets, [(0, 0x40)])

    def test_fused_watchdog(self):
        ctl, memory, resets = self.fixture((1 << 23) | (3 << 16))
        ctl.access(4, False, 0x8000)
        ctl.access(0, True, 0)
        self.assertEqual(memory[IO], 0x800c)
        ctl.advance(7.5)
        self.assertFalse(resets)
        ctl.advance(8)
        self.assertEqual(resets, [0])

    def test_reject_execution_range_and_invalid_keys(self):
        ctl, memory, _ = self.fixture(0)
        memory[IO+0xf420] = PF
        for addr, valid in [(PF, True), (ctl.addr, False)]:
            memory[IO+0xf420] = addr
            ctl.access(0xf400, False, 0x4004)
            if valid:
                ctl.access(0xf410, False, 0xaa996655)
                ctl.access(0xf410, False, 0x556699aa)
            ctl.access(0xf408, False, 0x8000)
            self.assertTrue(ctl.control & 0x2000)
            self.assertIsNone(ctl.pending)
        self.assertEqual(ctl.flash.pf[:4], b'boot')


if __name__ == '__main__':
    unittest.main()

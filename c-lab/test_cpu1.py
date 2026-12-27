"""Run the MIPS resolver independently of Python's prediction."""

import unittest
from settings import (
    catalog,
    SIM,
    FLAGS,
    build,
    defaults,
    edit_image,
    guest,
    layout,
    policy,
    resolve,
)
from front_panel import inspect, fields, install
from targets import encode


def setUpModule():
    build(watch=True)


class GuestPolicy(unittest.TestCase):
    def test_recovery(self):
        for i in range(len(catalog())):
            with self.subTest(build=i):
                start = bytearray(defaults(i))
                start[0x805F] = 37
                start[0x10022] = 92
                good = bytes(start)
                start[0x8029] = 255
                start[0x80DB] = 73
                grid = 0x8001 if i == 24 else 0x8100
                start[grid] = 0x11
                if i not in policy.FIXED:
                    start[0x42] = start[0x3E] = 1
                m = guest(i, start)
                issues = inspect(m, (i, 0, start, []))
                self.assertTrue(issues)
                self.assertEqual(m.c.get(SIM + 224) & 208, 208)
                self.assertFalse(m.changes)
                self.assertEqual(m.ee, start)
                install(m, fields((i, 0, start, [])))
                for key in (17, 17, 16, 17, 17, 12, 12):
                    m.c.put(SIM + 8, key)
                    m.step(18000)
                    m.c.put(SIM + 8, 0)
                    m.step(18000)
                self.assertFalse(m.c.get(SIM + 232))
                self.assertFalse(m.changes)
                patch = {
                    "cat1": {"radio": "ICOM", "baud": 9600},
                    "set": {"port_index": 3},
                    "antennas": [
                        {
                            "scope": "IN1" if i in policy.TWO else "A",
                            "index": 0,
                            "slot": 2,
                            "port": 2,
                        }
                    ],
                }
                if i not in policy.FIXED:
                    patch["policy"] = {policy.scopes(i)[0]: {"mode": "OFF"}}
                fixed, _ = edit_image(i, bytes(start), patch)
                self.assertEqual(fixed[0x805F], good[0x805F])
                self.assertEqual(fixed[0x10000:], good[0x10000:])
                self.assertFalse(inspect(guest(i, fixed), (i, 0, fixed, [])))

    def test_uart_unset_and_cancel(self):
        for i in range(len(catalog())):
            data = defaults(i)
            m = guest(i, data)
            items = fields((i, 0, data, []))
            install(m, items)
            m.c.put(SIM + 228, 1)

            def key(k):
                m.rx[1].extend([85, 85, 85, 1, k, k])
                m.step(18000)

            key(17)
            for _ in range(
                next(j for j, f in enumerate(items) if f["name"] == "PORT_INDEX")
            ):
                key(16)
            self.assertEqual(m.screen()[2].strip(), "UNSET")
            for k in (17, 16, 17, 12, 12):
                key(k)
            self.assertFalse(m.c.get(SIM + 232))
            self.assertEqual(data, m.ee)

    def test_last_row_rejection(self):
        for i in range(len(catalog())):
            bands = layout(i) >> 8 & 255
            m = guest(i, defaults(i))
            patch = {
                "set": {"beep": True, "light": 5},
                "policy": {policy.scopes(i)[0]: {"tun": {"1": True}}},
                "antennas": [
                    dict(
                        scope="IN2" if i in policy.TWO else "B",
                        index=bands - 1,
                        slot=1,
                        port=2,
                    )
                ],
            }
            with self.assertRaises(ValueError):
                resolve(m, encode(i, patch, bands, FLAGS))
            self.assertFalse(m.changes)

    def test_full_grids(self):
        for i in range(len(catalog())):
            two = i in policy.TWO
            patch = {"antennas": [], "selected": []}
            for scope in ("IN1", "IN2") if two else ("A", "B"):
                for n in range(layout(i) >> 8 & 255):
                    item = dict(scope=scope, index=n)
                    for slot, port in enumerate(([4, 5, 6] if two else [4, 3]), 1):
                        patch["antennas"].append(
                            dict(item, slot=slot, port=port, bypass=True)
                        )
                    patch["selected"].append(dict(item, slot=2))
            base = defaults(i)
            changed, writes = edit_image(i, base, patch)
            self.assertTrue(writes)
            self.assertFalse(inspect(guest(i, changed), (i, 1, changed, [])))
            self.assertEqual(edit_image(i, changed, patch)[1], [])

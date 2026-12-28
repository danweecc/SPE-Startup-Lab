"""Offline policy, workflow and full-image recovery regression."""

import csv
import tempfile
import unittest
from pathlib import Path

from settings import catalog, build, create, defaults, edit_image, policy, transaction

# isort: split
from recovery import pack, restore, unpack, verify


def setUpModule():
    build(watch=True)


class Policies(unittest.TestCase):
    def test_observations(self):
        for bank in ("a", "b"):
            with (
                Path(__file__).resolve().parents[1] / f"evidence/policy-{bank}.csv"
            ).open() as f:
                rows = list(csv.DictReader(f))
            self.assertEqual({int(x["id"]) for x in rows}, set(range(len(catalog()))))
            for row in rows:
                i = int(row["id"])
                side = int(bank == "b" and len(policy.scopes(i)) == 2)
                a = policy.addresses(i, side)
                self.assertNotEqual(row["control"], "error")
                if row["page"] == "CONFIG" and row["control"] != "none":
                    self.assertNotIn(i, policy.FIXED)
                    num = next(
                        j for j, k in enumerate(policy.MODES[1:]) if k in row["control"]
                    )
                    self.assertIn(f"{a[num]:x}:00>01", row["delta"])
                    self.assertEqual(
                        f"{a[4]:x}:fb>ff" in row["delta"], i in policy.RESET
                    )
                if row["page"] == "TUN ANT":
                    self.assertIn(f"{a[3]:x}:ff>fe", row["delta"])
                if row["page"] == "RX ANT":
                    self.assertIn(f"{a[5 if i in policy.ALSO else 4]:x}:", row["delta"])

    def test_all_builds(self):
        for i in range(len(catalog())):
            for key in policy.scopes(i):
                with self.subTest(i=i, scope=key):
                    base = defaults(i)
                    scope = (
                        ("IN2" if i in policy.TWO else "B") if key == "shared" else key
                    )

                    def apply(data, **kwargs):
                        return edit_image(i, data, {"policy": {key: kwargs}})[0]

                    tuned = apply(base, tun={"1": True})
                    self.assertTrue(policy.state(i, tuned)[key]["tun"]["1"])
                    entry = dict(scope=scope, index=0, slot=1)
                    with self.assertRaises(ValueError):
                        edit_image(
                            i, tuned, {"antennas": [dict(entry, port=1, bypass=True)]}
                        )
                    bypass = edit_image(
                        i, base, {"antennas": [dict(entry, port=1, bypass=True)]}
                    )[0]
                    self.assertEqual(apply(bypass, tun={"1": True}), tuned)
                    target = edit_image(i, base, {"selected": [dict(entry, slot=2)]})[0]
                    disabled = apply(target, rx={"2": "ONLY"})
                    self.assertEqual(disabled, apply(base, rx={"2": "ONLY"}))
                    if i in policy.ALSO:
                        self.assertEqual(
                            policy.state(i, apply(base, rx={"2": "ALSO"}))[key]["rx"][
                                "2"
                            ],
                            "ALSO",
                        )
                    if i in policy.FIXED:
                        with self.assertRaises(ValueError):
                            apply(base, mode="REMOTE")
                    else:
                        e = disabled
                        for mode in policy.MODES[1:]:
                            e = apply(e, mode=mode)
                            s = policy.state(i, e)[key]
                            self.assertEqual(s["mode"], mode)
                            self.assertEqual(s["ports"], 6)
                            self.assertEqual(
                                s["rx"]["2"], "RTX" if i in policy.RESET else "ONLY"
                            )
                            if i not in policy.TWO:
                                with self.assertRaises(ValueError):
                                    apply(e, rx={"2": "ONLY"})
                            self.assertEqual(e[0x10000:], base[0x10000:])
                        off = apply(e, mode="OFF")
                        self.assertEqual(policy.state(i, off)[key]["mode"], "OFF")
                    with self.assertRaises(ValueError):
                        edit_image(i, base, {"antennas": [dict(entry, port=2)]})
                    patch = dict(
                        antennas=[dict(entry, port=2), dict(entry, slot=2, port=1)]
                    )
                    swapped = edit_image(i, base, patch)[0]
                    self.assertEqual(edit_image(i, swapped, patch)[1], [])

    def test_controls(self):
        for i in range(len(catalog())):
            prefs = dict(port_index=3, light=8, contrast=6)
            if i != 11:
                prefs["fan"] = 2
            image = defaults(i)
            edited, _ = edit_image(i, image, {"set": prefs})
            for key, value in prefs.items():
                self.assertEqual(edited[policy.SCALARS[key][0]], value)
            self.assertEqual(edit_image(i, edited, {"set": prefs})[1], [])
            self.assertFalse(
                verify((i, 0, image), pack((i, 1, edited)))["regions"][
                    "factory_or_reserved"
                ]
            )
            with self.assertRaises(ValueError):
                edit_image(i, image, {"set": {"fan": 1 if i == 11 else 3}})

    def test_recovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            for i in range(len(catalog())):
                db = Path(tmp) / str(i)
                original = defaults(i)
                create(db, i, original)
                snap = transaction(db)
                backup = pack(snap)
                self.assertEqual(unpack(backup)[2], original)
                for bad in (backup[:-1], backup[:-1] + bytes([backup[-1] ^ 1])):
                    with self.assertRaises(ValueError):
                        unpack(bad)
                alt = bytearray(original)
                alt[0x805F] ^= 1
                alt[0x104DE] ^= 1
                blob = pack((i, 0, bytes(alt)))
                proof = verify(snap, blob)["confirmation"]
                with self.assertRaises(ValueError):
                    restore(db, blob, proof)
                self.assertEqual(transaction(db)[2], original)
                result = restore(db, blob, proof, True)
                self.assertEqual(result[2], alt)
                with self.assertRaises(ValueError):
                    restore(db, blob, proof, True)
                restore(db, backup, verify(result, backup)["confirmation"], True)
                self.assertEqual(transaction(db)[2], original)
                alt[179 if i in policy.TWO else 156] ^= 1
                with self.assertRaises(ValueError):
                    verify(snap, pack((i, 0, bytes(alt))))
                with self.assertRaises(ValueError):
                    verify(snap, pack(((i + 1) % len(catalog()), 0, original)))

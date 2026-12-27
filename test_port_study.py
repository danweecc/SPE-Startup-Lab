"""Firmware-free regression checks for the published hardware comparison."""

import unittest
from collections import Counter

from port_compare import STUDY, compare, rows


class Survey(unittest.TestCase):
    def test_inventory(self):
        sites = rows(STUDY / "port-sites.csv")
        vectors = rows(STUDY / "vectors.csv")
        builds = {r["build"] for r in sites}
        self.assertEqual(len(builds), 37)
        self.assertEqual(
            Counter(r["access"] for r in sites), dict(direct=383, indexed=507)
        )
        self.assertTrue(all(int(r["reads"]) and r["extracted_bits"] for r in sites))
        self.assertEqual(len(vectors), 512)
        self.assertTrue(all(int(r["services"]) for r in vectors))
        for n in builds:
            for cpu in ("M", "P"):
                expected = {0, 5, 24, 31, 32}
                if cpu == "P":
                    expected.update({9, 13, 17})
                    if not n.endswith("pk1"):
                        expected.add(21)
                self.assertEqual(
                    {
                        int(r["vector"])
                        for r in vectors
                        if r["build"] == n and r["cpu"] == cpu
                    },
                    expected,
                )
            for pad in ("RA14", "RA15"):
                found = [
                    r for r in sites if r["build"] == n and r["extracted_bits"] == pad
                ]
                self.assertEqual(
                    [(r["cpu"], r["vector_envelope"]) for r in found], [("M", "0")] * 4
                )
        for sub, phases in [("", 16), ("extra", 25), ("reverse", 1), ("peer", 2)]:
            states = rows(STUDY / sub / "port-states.csv")
            self.assertEqual(
                Counter(r["build"] for r in states), dict.fromkeys(builds, phases)
            )
            self.assertEqual(
                len({(r["build"], r["phase"]) for r in states}), len(states)
            )

    def test_trace_totals(self):
        services, reads = Counter(), Counter()
        for sub in ("", "extra", "reverse", "peer"):
            for r in rows(STUDY / sub / "irq-events.csv"):
                services[r["build"], r["cpu"], r["vector"]] += int(r["services"])
        for file in [
            "port-events",
            "extra/port-events",
            "reverse/port-events",
            "peer/port-events",
            "band-events",
            "special-events",
        ]:
            for r in rows(STUDY / (file + ".csv")):
                pc = int(r["pc"], 16)
                site = (int(r["ra"], 16) & 0xFFFFFF) - 8 if int(r["ra"], 16) else pc
                reads[r["build"], r["cpu"], r["bank"], site, pc] += int(r["reads"])
        for r in rows(STUDY / "vectors.csv"):
            self.assertEqual(
                services.pop((r["build"], r["cpu"], r["vector"])), int(r["services"])
            )
        for r in rows(STUDY / "port-sites.csv"):
            self.assertEqual(
                reads.pop(
                    (
                        r["build"],
                        r["cpu"],
                        r["bank"],
                        int(r["site"], 16),
                        int(r["load"], 16),
                    )
                ),
                int(r["reads"]),
            )
        self.assertFalse(services or reads)

    def test_comparison(self):
        resources, faults = compare()
        self.assertEqual(len(faults), 148)
        self.assertEqual(len({(x[0], x[1]) for x in faults}), 148)
        self.assertEqual(
            Counter(x[1] for x in faults if x[-1]), dict(swr=2, rd9=2, peer_low=37)
        )
        for name, data in [("resources", resources), ("parity", faults)]:
            self.assertEqual(
                [list(r.values()) for r in rows(STUDY / (name + ".csv"))],
                [list(map(str, r)) for r in data],
            )
        for r in rows(STUDY / "candidate-fault.csv"):
            self.assertEqual(r["lost"], "0")
            if r["phase"] == "peer_low":
                self.assertEqual((r["at5_peer_fault"], r["at5_fault"]), ("8", "64"))
            if r["phase"] == "rd9":
                self.assertEqual(r["end_mode"], "TX")
            if r["phase"] in ("drive", "swr"):
                self.assertEqual(r["at5_mode"], "FAULT")
                self.assertEqual(float(r["at5_watts"]), 0)
        a = rows(STUDY / "extra/port-states.csv")

        def raised(phase):
            return {r["build"] for r in a if r["phase"] == phase and r["RF1"] == "1"}

        self.assertEqual(raised("swr_recover"), raised("reverse_only_recover"))
        self.assertEqual(len(raised("swr_recover")), 7)
        self.assertFalse(raised("pin_only_recover"))

    def test_auxiliary(self):
        reads = rows(STUDY / "peer04.csv")
        self.assertEqual(len(reads), 37)
        for r in reads:
            self.assertTrue(int(r["PORTE_reads"]) > 0 and r["matched_RAM"])
            self.assertEqual(r["bits"], "10" if r["build"].endswith("pk1") else "16")
        a = rows(STUDY / "rail04.csv")
        self.assertEqual(len(a), 18)
        for r in a:
            self.assertEqual(r["tag04"], r["AN5"])
            self.assertIn(
                {0: "0.0", 93: "0.5", 186: "1.0"}[int(r["AN5"])] + " Vdc",
                r["display"].split("UPR")[0],
            )

"""Firmware-free checks on original traces and managed replacement replay."""
import unittest
from collections import Counter
from destination_evidence import rows
from filter_2k import scattering
from filter_harmonics import calculate


class SwitchPeriod(unittest.TestCase):
    def test_rail_changes(self):
        d={(x["build"],x["mode"]):x for x in rows("switch-period")}
        self.assertEqual(len(d),185)
        slow={x["build"] for x in rows("filter-sites") if x["ticks"]=="500"}
        self.assertEqual({b for (b,k),x in d.items() if x["RF0"]},slow)
        for (b,k),x in d.items():
            if k in ("zero","ramp"):
                for col in ("filter","RF1","RF0","RA7","L","C"):
                    self.assertEqual(x[col],d[b,"held"][col])
            if b in slow:
                self.assertEqual(x["RF0"],"90100 365100")
                self.assertEqual(x["filter"],"" if k=="adjacent" else "241500 262000")

    def test_same_band(self):
        d=list(rows("atu-request"))
        self.assertEqual(len(d),72)
        self.assertEqual(sum(x["match"]=="0" for x in d),12)
        for x in d:
            self.assertEqual(x["full"],"0")
            self.assertEqual(x["old_row"],x["final_row"])
            if x["match"]=="0":
                self.assertEqual((x["delta_us"],x["L"],x["C"],x["event3_us"]),
                                 ("-10000","12","90","219500"))

    def test_queue(self):
        data=list(rows("event-capacity"))
        self.assertEqual(len(data),444)
        self.assertEqual(len({(x["build"],x["cpu"]) for x in data}),74)
        for x in data:
            n=int(x["count"])
            self.assertEqual(int(x["retained"]),min(n,63))
            self.assertEqual(x["event3"]=="1",n<=63)
            self.assertEqual((x["min_result"],x["max_result"]),("0","0"))

    def test_candidates(self):
        def key(x):
            return x["build"],x["cpu"],x["address"]
        candidates={key(x) for x in rows("flag-sites") if x["reads"] and
                    x["other_stores"] and x["clear_sites"]}
        seen={key(x) for x in rows("flag-observed")}
        self.assertTrue(seen<=candidates)
        self.assertEqual(len({x[:2] for x in seen}),74)

    def test_network(self):
        for code in range(7):
            for k in range(1600,270001,200):
                r,t=scattering(code,k)
                self.assertAlmostEqual(abs(r)**2+abs(t)**2,1,places=10)
        results=list(calculate())
        self.assertEqual(len(results),65)
        self.assertEqual(results[2][1:4],[4,7140,0.1])
        self.assertEqual(results[2][8],72.94)
        with self.assertRaises(ValueError):
            scattering(7,7140)

    def test_managed(self):
        data=list(rows("managed-level"))
        self.assertEqual(len(data),37)
        for x in data:
            self.assertEqual(x["phase"],"3")
            self.assertEqual(x["during"],x["initial"])
            self.assertNotEqual(x["during"],x["final"])
            self.assertEqual([x[k] for k in "ant next_ant L trim undo slot_bytes".split()],
                             ["1","2","0","1","0","1"])
        data=list(rows("managed-search"))
        self.assertEqual(len(data),37)
        self.assertTrue(all(x["overlap"]=="0" and x["no_rewrite"]=="1" and
                            float(x["final_swr"])<1.2 for x in data))

    def test_abort(self):
        data=list(rows("managed-abort"))
        self.assertEqual(Counter(x["case"] for x in data),
                         dict.fromkeys("drive ptt loss over comparator retune cancel".split(),37))
        self.assertTrue(all(x["changes"]=="0" for x in data))

    def test_store_index(self):
        stores=list(rows("byte-index"))
        self.assertEqual(len({(x["build"],x["cpu"]) for x in stores}),74)
        self.assertEqual(sum(len(x["stores"].split()) for x in stores),45932)

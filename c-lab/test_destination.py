"""Regression checks for retained routes and mismatches in offline replay."""
import unittest
from collections import Counter
from destination_evidence import rows, mapping, passive, group


class Destination(unittest.TestCase):
    def test_latched(self):
        control = group("destination", "control")
        self.assertEqual(len(control), 73)
        for case in ("back","third","repeat","loss"):
            samples = group("destination",case)
            self.assertEqual(samples.keys(), control.keys())
            for key,(trial,) in samples.items():
                for field in "first_us first_row L C side filter ant".split():
                    self.assertEqual(trial[field],control[key][0][field],(key,case,field))
                if case == "loss":
                    self.assertEqual(trial["final_row"],trial["first_row"])

    def test_command_pins(self):
        d = list(mapping())
        self.assertEqual(len(d),73)
        self.assertEqual(sum(bool(x["read_pc"]) for x in d),63)
        for x in d:
            self.assertGreaterEqual(x["lead_us"],10000)
            large = x["build"].endswith(".pk1")
            for chip,known in ((20,1023),(21,8191 if large else 1023),(22,0 if large else 511)):
                self.assertEqual(int(x[f"E{chip}_changed"],16) & ~known,0)
        self.assertEqual([{k:str(v if v is not None else "") for k,v in x.items()} for x in d],
                         list(rows("destination-map")))

    def test_filter(self):
        history = list(rows("destination-long"))
        self.assertEqual(len(history),185)
        stale = {x["build"] for x in history if x["route"]=="old"}
        self.assertEqual(Counter(b[-1] for b in stale),dict(zip("2345",(5,3,4,1))))
        for x in history:
            expected = x["build"] in stale and x["ms"]!="4500"
            self.assertEqual(x["route"],"old" if expected else "final")
        offsets = list(rows("destination-offset"))
        self.assertEqual(len(offsets),259)
        for x in offsets:
            self.assertEqual(x["row"],x["desired_row"])
            self.assertEqual(x["filter"]!=x["desired_filter"],
                             x["build"] in stale and int(x["offset_us"]) in (-10000,100))

    def test_detector(self):
        d = list(passive())
        self.assertEqual(len(d),84)
        self.assertTrue(all(x["mw"]>0 and x["tail_1ms_AN0"]==x["zero_1ms_AN0"] for x in d))
        self.assertEqual(sum(x["cold_10ms_AN0"]==x["cold_10ms_AN2"]==0 for x in d),28)

    def test_plans(self):
        cases = {"cat":(1,4,7140,0,8),"cat_repeat":(3,4,7140,0,12),
                 "loss":(1,0,50500,0,0),"replace":(2,0,14060,8,0)}
        data = list(rows("plans"))
        self.assertEqual({(int(x["id"]),x["case"]) for x in data},
                         {(i,k) for i in range(37) for k in cases})
        for x in data:
            expected=list(cases[x["case"]])
            if not list(rows("filter-sites"))[int(x["id"])]["build"].endswith(".pk1"):
                expected[-1] += {"cat":2, "cat_repeat":4}.get(x["case"],0)
            self.assertEqual([int(x[k]) for k in "generation phase khz fault writes".split()],
                             expected)

    def test_request_and_dispatch(self):
        sites=list(rows("filter-sites"))
        self.assertEqual(len({x["build"] for x in sites}),37)
        stale={x["build"] for x in sites if x["second_prior"]=="2"}
        self.assertEqual(len(stale),13)
        self.assertEqual(stale,{x["build"] for x in sites if x["filter"]=="32"})
        queue=list(rows("filter-queue"))
        for x in sites:
            if x["build"] not in stale:
                if x["clear_us"]:
                    self.assertLess(int(x["clear_us"]),int(x["second_us"]))
                continue
            self.assertEqual((x["ticks"],x["busy_branch"]),("500","0x2b38"))
            self.assertEqual(int(x["clear_us"])-int(x["second_us"]),7000)
            for delay,expected in (("100",[3,160,32]),("25000",[3,160,32,3,288,256])):
                seq=[int(y["value"]) for y in queue
                     if y["build"]==x["build"] and y["delay_us"]==delay]
                self.assertEqual(seq,expected)

    def test_filter_window(self):
        data=list(rows("filter-window"))
        self.assertEqual(len(data),526)
        stale={x["build"] for x in rows("filter-sites") if x["second_prior"]=="2"}
        for x in data:
            self.assertEqual(x["row"],x["direct_row"])
            self.assertEqual(x["filter"]!=x["direct_filter"],
                             x["build"] in stale and int(x["delay_us"])<=6000)

    def test_filter_response(self):
        from analog_rf import FilterRF
        from types import SimpleNamespace
        for selection in (32,2):
            m=SimpleNamespace(i2c=SimpleNamespace(word=lambda _:selection),adc=[0]*9)
            model=FilterRF()
            v=model.sample(m,False,28500,90,8,10)
            self.assertEqual((v[1]>v[0],v[2]<10),(selection==32,selection==32))
        data=list(rows("filter-response"))
        self.assertEqual(len(data),444)
        for khz,an1 in (("3600","0"),("28500","279")):
            stale=[x for x in data if x["elapsed_us"]=="200000" and
                   x["khz"]==khz and x["filter"]=="32"]
            self.assertEqual(len(stale),13)
            self.assertTrue(all(x["AN1"]==an1 for x in stale))

    def test_route_guard(self):
        d=list(rows("filter-bias"))
        self.assertEqual(len(d),74)
        for x in d:
            self.assertGreater(int(x["transfer_step"]),0)
            inject=x["inject"]=="1"
            self.assertEqual(x["fault"],"32" if inject else "0")
            for k in ("bias_samples","release_samples"):
                self.assertEqual(int(x[k])==0,inject)
        d=list(rows("filter-stress"))
        self.assertEqual(len(d),111)
        for x in d:
            self.assertEqual(x["fault"],{"burst":"0","bad_gpio":"32","conflict":"8"}[x["case"]])
            self.assertEqual(x["mismatch_samples"],"0")
            self.assertEqual(x["writes_under_drive"],"0")
            if x["case"]=="burst":
                self.assertEqual((x["phase"],x["khz"]),("4","3600"))
                self.assertIn(x["filter"],("5","256"))

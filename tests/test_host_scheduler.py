import tempfile
import unittest
from contextlib import contextmanager
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fleet_regression import merge, reference
from host_scheduler import PanelScheduler, choose, preferred


class Tests(unittest.TestCase):
    def test_choices(self):
        row = {
            "reference_runs": "3 3 3",
            "serial_runs": "2 2 2",
            "dual_runs": "1.95 1.95 1.95",
        }
        self.assertEqual(choose(row), "serial")
        row["dual_runs"] = "1.4 7 1.5"
        self.assertEqual(choose(row), "dual")
        row["dual_runs"] = "1.4 7 nan"
        with self.assertRaises(ValueError):
            choose(row)

    def test_corrupt(self):
        with tempfile.TemporaryDirectory() as temp:
            p = Path(temp) / "cache"
            with (
                patch("host_scheduler.CACHE", p),
                patch.dict("os.environ", SPE_SCHEDULER="auto"),
            ):
                self.assertEqual(preferred(), "reference")
                p.write_text("bad")
                self.assertEqual(preferred(), "reference")

    def test_lifetime(self):
        calls = []

        @contextmanager
        def cores(dual):
            calls.append(dual)
            try:
                yield
            finally:
                calls.append("closed")

        c = SimpleNamespace(backend="native", partner=None)
        a = SimpleNamespace(m=c, p=c, cores=cores)
        s = PanelScheduler("dual")
        s.attach(a)
        s.attach(a)
        s.attach(SimpleNamespace(m=c, p=c, cores=cores))
        s.close()
        s.close()
        self.assertEqual(calls, [True, "closed", True, "closed"])
        c.backend = "python"
        s.attach(a)
        self.assertIsNone(s.context)

    def test_merge(self):
        parts = [{"host": str(i), "index": i, "count": 4, "rows": []} for i in range(4)]
        for i, row in enumerate(reference()):
            parts[i % 4]["rows"].append(dict(row, id=i))
        self.assertEqual(len(merge(parts[::-1])), 37)
        for bad in (parts[:-1], parts + [parts[0]]):
            with self.assertRaises(ValueError):
                merge(bad)
        parts[2]["rows"][0]["state"] = "bad"
        with self.assertRaises(ValueError):
            merge(parts)

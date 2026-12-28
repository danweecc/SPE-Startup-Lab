"""Run the firmware-free unittest modules, excluding standalone script fixtures."""
import os
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


def main():
    os.chdir(ROOT)
    sys.path.insert(0, str(ROOT / "simulator"))
    # Some archived test_*.py scripts consume firmware paths at import time.
    modules = sorted(
        p.stem for p in (ROOT / "tests").glob("test_*.py")
        if "unittest.TestCase" in p.read_text(encoding="utf-8-sig")
    )
    suite = unittest.defaultTestLoader.loadTestsFromNames(modules)
    return not unittest.TextTestRunner(verbosity=2 if "-v" in sys.argv else 1).run(suite).wasSuccessful()


if __name__ == "__main__":
    sys.exit(main())

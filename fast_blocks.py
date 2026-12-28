"""Launch the simulator's fast_blocks.py from the repository root."""
import runpy
import sys
from pathlib import Path

folder = Path(__file__).resolve().parent / "simulator"
sys.path.insert(0, str(folder))
if __name__ == "__main__":
    runpy.run_path(str(folder / "fast_blocks.py"), run_name="__main__")
else:
    from simulator import fast_blocks as implementation
    sys.modules[__name__] = implementation

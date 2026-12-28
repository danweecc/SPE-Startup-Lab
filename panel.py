"""Launch the simulator's panel.py from the repository root."""
import runpy
import sys
from pathlib import Path

folder = Path(__file__).resolve().parent / "simulator"
sys.path.insert(0, str(folder))
if __name__ == "__main__" and "--compare" in sys.argv:
    sys.argv.remove("--compare")
    sys.path.insert(0,str(folder.parent/"c-lab"))
    import compare_panel
    compare_panel.main()
elif __name__ == "__main__":
    runpy.run_path(str(folder / "panel.py"), run_name="__main__")
else:
    from simulator import panel as implementation
    sys.modules[__name__] = implementation

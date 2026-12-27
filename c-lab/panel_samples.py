"""Save the simulated LCD pixels at native resolution and 4x nearest neighbor."""

from pathlib import Path
from tempfile import TemporaryDirectory
from unified import Unified, new_workspace, catalog
from virtual_pa import VirtualPA
import sys


def capture(out):
    from PIL import Image

    with TemporaryDirectory() as d:
        p = Path(d) / "sample"
        new_workspace(p, 7)
        r = Unified(p, True)
        r.features_on(1)
        r.frequency(14050)

        def save(name, ms, expected=None):
            r.advance(ms)
            assert r.mode == (expected or name), (name, r.mode)
            image = Image.frombytes(
                "1", (240, 64), bytes(x ^ 255 for x in r.display_bitmap())
            )
            image.save(out / (name + ".png"))
            image.resize((960, 256), Image.Resampling.NEAREST).save(
                out / (name + "-4x.png")
            )

        save("STANDBY", 200)
        for key, name in [
            (17, "SET"),
            (12, None),
            (14, "CAT"),
            (17, "Edit"),
            (17, "Confirm"),
            (12, None),
            (12, None),
            (6, "Manual"),
            (12, None),
        ]:
            r.put(111, key)
            if name:
                save(name, 180, ("STANDBY" if key == 6 else "MENU"))
                if name == "Manual":
                    r.lcd_dark(True)
                    save("Manual-dark", 180, "STANDBY")
                    r.lcd_dark(False)
            else:
                r.advance(180)
        r.pa = VirtualPA(catalog()[7]["name"], 25, 0.5, 25)
        r.p.port[5] = 0
        save("STANDBY_TX", 160)
        r.p.port[5] = 4096
        r.advance(150)
        r.load = 55 + 5j
        r.pa.drive = 8
        r.put(111, 13)
        r.advance(80)
        r.p.port[5] = 0
        save("TX", 1600)


if __name__ == "__main__":
    capture(Path(sys.argv[1]))

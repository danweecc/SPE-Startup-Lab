"""One-bit 240 x 64 layout experiment. Pure software, no display commands."""

from pathlib import Path
import sys

FONT = Path(__file__).resolve().parent.parent.joinpath("evidence", "spe-font.bin").read_bytes()
# Only two numeric sizes. Rasterize once, then reuse fixed-width glyphs.
from functools import lru_cache
from math import hypot


@lru_cache(None)
def numeral(c, n, *, width=None, height=None):
    def bar(x, y, x1, y1):
        t = max(
            0,
            min(
                1,
                ((u - x) * (x1 - x) + (v - y) * (y1 - y))
                / ((x1 - x) ** 2 + (y1 - y) ** 2),
            ),
        )
        return hypot(u - x - t * (x1 - x), v - y - t * (y1 - y)) <= 0.49

    def ring(y, h):
        dx = max(abs(u - 2.5) - 0.84, 0)
        dy = max(abs(v - y) - (h - 1.66), 0)
        return 0.67 <= hypot(dx, dy) <= 1.66

    pixels = []
    width = width or 5 * n
    height = height or 7 * n
    for j in range(height):
        for i in range(width):
            u = (i + 0.5) * 5 / width
            v = (j + 0.5) * 7 / height
            if c == "0":
                on = ring(3.5, 3.5)
            elif c == "1":
                on = bar(1, 1.52, 2.85, 0.5) or (2.36 <= u <= 3.34 and v > 0.5)
            elif c == "2":
                on = (
                    (ring(1.95, 1.95) and (v < 1.95 or u >= 3.78 and v < 2.55))
                    or bar(4.1, 2.65, 0.55, 5.9)
                    or (v > 6 and u > 0.1)
                )
            elif c == "3":
                on = (
                    ring(1.99, 1.99)
                    and (u > 2 or v < 1)
                    or ring(5.01, 1.99)
                    and (u > 2 or v > 6)
                )
            elif c == "4":
                on = (
                    bar(0.56, 4.53, 3.33, 0.5)
                    or (3.05 < u < 4.05 and v > 0.48)
                    or (4.15 < v < 5.12)
                )
            elif c == "5":
                on = (
                    (v < 1 or u < 1 and v < 3.5)
                    or ring(4.75, 2.25)
                    and (u > 2 or v < 3.55 or v > 6)
                )
            elif c == "6":
                on = ring(4.76, 2.24) or ring(3.5, 3.5) and (v < 1.18 or u < 1.1)
            elif c == "7":
                on = v < 1 or bar(4.42, 0.75, 1.51, 6.6)
            elif c == "8":
                on = ring(1.99, 1.99) or ring(5.01, 1.99)
            elif c == "9":
                on = ring(2.24, 2.24) or ring(3.5, 3.5) and (v > 5.82 or u > 3.9)
            if on:
                pixels.append((i, j))
    return pixels


class Screen:
    def __init__(self):
        self.bits = bytearray(1920)

    def rect(self, x, y, w, h, ink=1):
        assert 0 <= x <= x + w <= 240 and 0 <= y <= y + h <= 64
        for j in range(y, y + h):
            for i in range(x, x + w):
                p = 30 * j + i // 8
                bit = 128 >> (i % 8)
                if ink:
                    self.bits[p] |= bit
                else:
                    self.bits[p] &= 255 - bit

    def text(self, x, y, s, scale=1, ink=1):
        for c in s:
            glyph = FONT[(ord(c) - 32) * 8 : (ord(c) - 31) * 8]
            for j in range(7):
                for i in range(5):
                    if glyph[j] & (32 >> i):
                        self.rect(x + i * scale, y + j * scale, scale, scale, ink)
            x += 6 * scale

    def number(self, x, y, s, n=3):
        for c in s:
            if c == ".":
                self.rect(x, y + 6 * n, n, n)
                x += 2 * n
                continue
            if c != " ":
                for i, j in numeral(c, n):
                    self.rect(x + i, y + j, 1, 1)
            x += 6 * n
        return x

    def meter(self, x, y, w, fraction):
        n = round(w * min(1, max(0, fraction)))
        self.rect(x, y, n, 6)
        self.rect(x + n, y + 5, w - n, 1)
        for i in range(11):
            t = round((w - 1) * i / 10)
            self.rect(x + t, y + 6, 1, 3 if i % 5 == 0 else 1)

    def custom_tiles(self):
        # Count distinct non-ROM cells, accepting reverse video for free.
        known = {tuple(v & 63 for v in FONT[j : j + 8]) for j in range(0, 1024, 8)}
        tiles = set()
        for y in range(0, 64, 8):
            for x in range(0, 240, 6):
                glyph = tuple(
                    sum(
                        (
                            (
                                self.bits[30 * (y + j) + (x + i) // 8]
                                >> (7 - (x + i) % 8)
                            )
                            & 1
                        )
                        << (5 - i)
                        for i in range(6)
                    )
                    for j in range(8)
                )
                rev = tuple(v ^ 63 for v in glyph)
                if glyph not in known and rev not in known:
                    tiles.add(min(glyph, rev))
        return tiles

    def image(self):
        from PIL import Image

        return (
            Image.frombytes("1", (240, 64), bytes(self.bits))
            .convert("L")
            .point(lambda x: 255 - x)
        )


def panel(tx=False, khz=14060, watts=400, swr=1.06, ant_swr=1.92, temp=32):
    s = Screen()
    s.rect(0, 0, 240, 9)
    for x, label in [
        (6, "TX" if tx else "RX"),
        (30, "20m"),
        (60, "IN 1"),
        (96, "ANT 1"),
        (144, "ATU ON"),
        (204, "LOW"),
    ]:
        s.text(x, 0, label, ink=0)
    for x in (23, 53, 89, 137, 191):
        s.rect(x, 1, 1, 6, 0)
    f = f"{khz / 1000:.3f}"
    if tx:
        s.number(0, 16, f"{watts:4}")
        s.text(78, 22, "W", 2)
        s.rect(96, 14, 1, 23)
        s.text(102, 16, "SWR")
        s.text(102, 28, "ATU")
        s.number(126, 16, f"{swr:.2f}")
        s.text(198, 16, "ANT")
        s.text(198, 28, f"{ant_swr:.2f}")
        s.meter(3, 40, 234, watts / 1300)
    else:
        s.number(6, 16, f, 4)
        s.text(136, 30, "MHz", 2)
        s.rect(180, 15, 1, 30)
        s.text(192, 16, "READY")
        s.text(192, 29, "CAT", 2)
        s.rect(3, 48, 234, 1)
    s.text(6, 56, f + " MHz" if tx else "OPERATE")
    s.text(84, 56, "31.1 V")
    s.text(144, 56, "19.4 A" if tx else " 0.0 A")
    s.text(210, 56, f"{temp} C")
    return s


if __name__ == "__main__":
    from PIL import Image

    dest = Path(sys.argv[1])
    for tx in (False, True):
        screen = panel(tx)
        print("TX" if tx else "RX", len(screen.custom_tiles()), "custom cells")
        img = screen.image()
        name = "tx" if tx else "rx"
        img.save(dest / (name + ".png"))
        preview = Image.new("RGB", img.size, "#cbe6c3")
        preview.paste("#112e29", (0, 0, 240, 64), img.point(lambda x: 255 - x))
        preview.resize((960, 256), Image.Resampling.NEAREST).save(
            dest / (name + "-4x.png")
        )

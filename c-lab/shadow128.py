"""Disposable candidate-placement experiment. Never modifies a real workspace."""

from concurrent.futures import ProcessPoolExecutor
from unittest.mock import patch
import json, powercuts, page_bus
from page_bus import BASE, Bus

# Arbitrary, page aligned hypothesis in U3. No hardware routing.
START = 0xC000
LIMIT = 131072


class Shadow(Bus):
    def attach(self, m):
        self.shadow = bytearray(m.ee[:LIMIT])
        assert len(self.shadow) == LIMIT
        attached = super().attach(m)
        m.ee[:START] = self.shadow[:START]
        m.ee[START + 10496 : LIMIT] = self.shadow[START + 10496 : LIMIT]
        return attached

    def loc(self, a):
        span = 128 if self.emergency else 10496
        if a >= BASE:
            assert 0 <= a - BASE < span
            return self.shadow, START + a - BASE
        assert 0 <= a < LIMIT and not START <= a < START + span
        return self.shadow, a

    def program(self, a, data):
        super().program(a, data)
        # Mirror only application pages back into the harness snapshot.
        # This keeps scratch content out of the logical backup comparison.
        if a < BASE:
            k = a & ~63
            self.m.ee[k : k + 64] = self.shadow[k : k + 64]


def trial(i):
    with patch.object(powercuts, "Bus", Shadow), patch.object(page_bus, "Bus", Shadow):
        return powercuts.run((i, 2027, True)), powercuts.run((i, 2027, False))


if __name__ == "__main__":
    with ProcessPoolExecutor(5) as pool:
        for x in pool.map(trial, range(37)):
            print(json.dumps(x), flush=True)

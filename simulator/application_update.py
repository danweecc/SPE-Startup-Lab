"""Offline full application updates with an external simulator recovery copy.

The object represents a powered-down virtual pair. No transport or vendor
bootloader is involved. Keep the host backup alive across simulated cuts.
"""
from flash import PAGE, PF, Pair, digest, halves, parse, profile, require


class Update:
    def __init__(self, pair, package, reserved=()):
        require(profile(package) is not None, "unknown application package")
        self.pair = pair
        self.records = parse(package)
        self.images = halves(self.records)
        self.order = []
        self.before = tuple(bytes(chip.pf) for chip in pair.chips)
        self.after = tuple(img + old[len(img):] for img, old in zip(self.images, self.before))
        for chip, image in zip(pair.chips, self.images):
            require(len(image) <= len(chip.pf), "capacity")
            require(digest(chip.boot) == chip.seal, "bad initial sentinel")
        for i, low, high in reserved:
            require(i in (0, 1) and low < high, "bad reservation")
            require(high <= PF or low >= PF + len(self.images[i]), "reserved page")
        for j, _ in self.records:
            self.order.append((int(j >= 64), (j % 64) * PAGE))
        self.committed = None

    def program(self, rollback=False, cut=None):
        """Re-scan each time. cut=(record_index, bytes_written_after_erase)."""
        if cut is not None:
            index, count = cut
            require(0 <= index < len(self.order) and 0 <= count <= PAGE and count % 4 == 0,
                    "bad cut point")
        self.committed = None
        goal = self.before if rollback else self.after
        for chip in self.pair.chips:
            require(digest(chip.boot) == chip.seal, "boot sentinel damaged")
        for index, (side, offset) in enumerate(self.order):
            chip = self.pair.chips[side]
            page = goal[side][offset:offset+PAGE]
            stop = cut is not None and index == cut[0]
            if stop or chip.pf[offset:offset+PAGE] != page:
                chip.erase(PF + offset)
                count = cut[1] if stop else PAGE
                if count:
                    chip.write(PF + offset, page[:count])
                if stop:
                    return False
                require(chip.pf[offset:offset+PAGE] == page, "bad page readback")
        self.verify(goal)
        self.committed = goal
        return True

    def verify(self, goal):
        for chip, expected in zip(self.pair.chips, goal):
            require(chip.pf == expected and digest(chip.boot) == chip.seal,
                    "incomplete pair or modified sentinel")

    def application(self):
        require(self.committed is self.after, "target pair has not committed")
        self.verify(self.after)
        self.pair.verify(self.images)
        return tuple(bytes(c.pf[:len(b)]) for c, b in zip(self.pair.chips, self.images))

"""Local, versioned full CPU1 EEPROM backups. No firmware or physical port."""

import hashlib
import struct

from flash import catalog
from settings_store import SIZE, update

HEADER = struct.Struct("<8sIQ32s")
MAGIC = b"SPEEEP01"
LENGTH = HEADER.size + SIZE + 32


def pack(snapshot):
    i, n, data = snapshot[:3]
    if len(data) != SIZE:
        raise ValueError("wrong image length")
    raw = HEADER.pack(MAGIC, i, n, bytes.fromhex(catalog()[i]["sha256"])) + data
    return raw + hashlib.sha256(raw).digest()


def unpack(blob):
    if len(blob) != LENGTH or hashlib.sha256(blob[:-32]).digest() != blob[-32:]:
        raise ValueError("backup length or checksum mismatch")
    magic, i, n, digest = HEADER.unpack_from(blob)
    if magic != MAGIC or i >= len(catalog()) or digest.hex() != catalog()[i]["sha256"]:
        raise ValueError("unknown backup version or profile")
    return i, n, blob[HEADER.size : -32]


def verify(snapshot, blob):
    i, n, data = snapshot[:3]
    src, revision, target = unpack(blob)
    if i != src:
        raise ValueError("wrong model or build")
    changes = [k for k, (a, b) in enumerate(zip(data, target, strict=True)) if a != b]
    identity = 179 if catalog()[i]["name"].endswith(".pk1") else 156
    if identity in changes:
        raise ValueError("hardware identity mismatch")
    # Classify only documented offsets as settings. Unknown bytes require
    # the same explicit opt-in as factory data.
    import policy

    bands = 10 if i == 24 else 11 if i in policy.TWO else 12
    grid = 0x8001 if i == 24 else 0x8100
    known = {1, 0x7FFF, 0x8000, 0x80DB} | set(range(grid, grid + 4 * bands))
    if i not in policy.TWO:
        known.add(44)
    if i != 11:
        known.add(0x80DC)
    if i in policy.ALSO:
        known.update((0x80E4, 0x80E5))
    for base in (0x8029, 0x8044):
        known.update(range(base, base + 11))
    for g in range(len(policy.scopes(i))):
        a = policy.addresses(i, g)
        known.update(a[3:5])
        if i in policy.ALSO:
            known.add(a[5])
        if i not in policy.FIXED:
            known.update(a[:3])
    if i in policy.TWO:
        known.add(0)
    regions = {"factory_or_reserved": 0, "atu_or_upper": 0, "settings": 0}
    for k in changes:
        if k >= 0x10000:
            key = "atu_or_upper"
        elif k not in known:
            key = "factory_or_reserved"
        else:
            key = "settings"
        regions[key] += 1
    return dict(
        build=i,
        revision=n,
        source_revision=revision,
        changes=len(changes),
        regions=regions,
        current=hashlib.sha256(data).hexdigest(),
        target=hashlib.sha256(target).hexdigest(),
        confirmation=hashlib.sha256(pack(snapshot) + blob).hexdigest(),
    )


def restore(path, blob, confirmation, protected=False, *, preview=False):
    def apply(i, n, data):
        info = verify((i, n, data), blob)
        if confirmation != info["confirmation"]:
            raise ValueError("preview expired or confirmation mismatch")
        if not protected and (
            info["regions"]["factory_or_reserved"] or info["regions"]["atu_or_upper"]
        ):
            raise ValueError("protected differences require explicit local recovery")
        return unpack(blob)[2], []

    result = update(path, apply, preview)
    if result[2] != unpack(blob)[2]:
        raise RuntimeError("restore readback failed")
    return result

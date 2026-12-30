"""Virtual wiring selected by application pair. No physical series inference."""

from functools import lru_cache
from typing import NamedTuple

MODELS = {
    "pk1": "2K-FA",
    "pk2": "1.3K-FA",
    "pk3": "1.5K-FA",
    "pk4": "1.5K Taurus",
    "pk5": "1K Taurus",
}

class BoardFamily(NamedTuple):
    controller: str
    levels: tuple
    reference_v: float
    current_zero: int = 0
    current_step: float = .8064
    power_pad: str = ""


# Indicative transfer curves. Exact package overrides remain in identify().
FAMILIES = {
    1: BoardFamily("encoded", (800,1100,2000), 48.),
    2: BoardFamily("direct", (500,900,1300), 50.3),
    3: BoardFamily("direct", (500,1000,1500), 48.),
    4: BoardFamily("direct", (500,1000,1500), 48., 512, .8695, "RA6"),
    5: BoardFamily("direct", (500,1000), 38., 512, .8695),
}
BY_MODEL = {model:FAMILIES[int(ext[-1])] for ext,model in MODELS.items()}

SELECT = ("6/4", "10", "12", "15", "17", "20", "30", "40", "80", "160")
WORDS = {1 << i: band for i, band in enumerate(SELECT)}
WORDS[0x8080] = "60"
ENCODED = ("6", "10/12/15", "17/20", "30", "40/60", "80", "160")


@lru_cache(None)
def identify(m, p, name=None):
    from flash import stock_catalog as catalog

    hits = [
        x["name"] for x in catalog() if tuple(i["sha"] for i in x["images"]) == (m, p)
    ]
    if name:
        matches = [n for n in hits if n.casefold() == name.casefold()]
        hits = matches or hits
    if not hits:
        return ("Unknown", "raw", None, False, "raw")
    model = " or ".join(sorted({MODELS[h.split(".")[-1]] for h in hits}))
    if all(BY_MODEL[MODELS[h[-3:]]].controller == "encoded" for h in hits):
        return (
            model,
            "encoded",
            0 if hits == ["17_05_11_A.pk1"] else 0xE0,
            True,
            "shared",
        )
    return (
        model,
        "direct",
        0xEC,
        False,
        "OC2" if hits == ["14_10_15_A_15s.pk2"] else "dual",
    )


def profile(r):
    target=getattr(r,"wiring_target",None)
    if target is None:
        target=(r.m.spec["sha"], getattr(r, "wiring_peer", r.p.spec["sha"]), getattr(r, "package_name", None))
    model, path, dir_b, rails, fan = identify(*target)
    return {
        "model": model,
        "path": path,
        "dir_b": dir_b,
        "rails": rails,
        "fan": fan,
        "four_m": "1.3K-FA" in model,
        "power_pad": (BY_MODEL[model].power_pad or None) if model in BY_MODEL else None,
    }


def band_label(cfg, word):
    if cfg["path"] != "direct":
        return None
    if word == 1 and not cfg["four_m"]:
        return "6"
    return WORDS.get(word)


def auxiliary(word):
    """Decode CPU2 21h before the inverting output stages."""
    return {
        "code1": 15 - (word & 15),
        "code2": 15 - ((word >> 7) & 15),
        "enable1": (word >> 4) & 1,
        "enable2": (word >> 11) & 1,
        "relay1": (word >> 5) & 1,
        "relay2": (word >> 12) & 1,
        "route": ((~word >> 6) & 1) | ((~word >> 12) & 6),
        "b7": word >> 15 & 1,
    }


def direct(bus, board):
    """Pass through raw output lines even during intermediate patterns."""
    if board["path"] != "direct" or 34 not in bus.chips or any(bus.chips[34].reg[:2]):
        return None
    return bus.word(34)

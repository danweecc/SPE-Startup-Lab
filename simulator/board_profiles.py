"""Virtual wiring selected by application pair. No physical series inference."""

from functools import lru_cache

MODELS = {
    "pk1": "2K-FA",
    "pk2": "1.3K-FA",
    "pk3": "1.5K-FA",
    "pk4": "1.5K Taurus",
    "pk5": "1K Taurus",
}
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
    if model == "2K-FA":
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
        "power_pad": "RA6" if model == "1.5K Taurus" else None,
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

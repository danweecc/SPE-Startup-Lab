"""Offline 2011 2K command path, sheets 7 and 15. No threshold for VPA is shown."""

from typing import NamedTuple


class BiasPath(NamedTuple):
    request: bool
    positive: bool
    drain_available: bool


def bias_path(request, comparator, rail):
    # Assume healthy auxiliary supplies, connected jumpers and normal local trims.
    # D6/D7 inhibit independently of the D9 processor input. S7 is separate.
    positive = bool(request and not comparator)
    return BiasPath(bool(request), positive, positive and rail > 0)

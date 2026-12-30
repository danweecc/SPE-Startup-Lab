"""2K-FA sheet 15 comparator RC and sheet 7 wiper sensitivity, offline only."""
from math import log, log1p
from pathlib import Path
from fidelity_run import save


def crossing(trim, fraction, level=2.0):
    """Two separate step responses. All returned times in microseconds."""
    if not (0 <= trim <= 1 and 0 < fraction < 1):
        raise ValueError("invalid fraction")
    rc = 1000 * 10e-9 * 1e6
    rise = -rc * log1p(-fraction)
    fall = -rc * log(fraction)
    # Negative supply clamp through D2/D3, positive path via R6/R7.
    # See hardware/BIAS-RECOVERY.md. No feedback delay assumed here.
    low = 4750 + 5000 * (1-trim)
    high_off = 5000 * trim
    high_on = high_off + 3920
    off = -9.35 * low / (high_off + low)
    on = 5 * low / (high_on + low)
    if not off < level < on:
        return rise, fall, off, on, None, None
    tau_off = .047 * low * high_off / (high_off + low)
    tau_on = .047 * low * high_on / (high_on + low)
    down = tau_off * log((on-off)/(level-off))
    up = tau_on * log((on-off)/(on-level))
    return rise, fall, off, on, down, up


if __name__ == '__main__':
    import sys
    rows = []
    for trim in (.25, .5, .75):
        for threshold in (.1, .5, .9):
            values = crossing(trim, threshold)
            rows.append([trim, threshold, *(round(x, 4) for x in values)])
    save(Path(sys.argv[1]), 'trim fraction rc_rise_us rc_fall_us off_v on_v '
         'wiper_down_us wiper_up_us', rows)

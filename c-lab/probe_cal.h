/* CPU1 only. Standby ATU probe calibration from the modeled 40 m
 * pickoff. References are raw envelope codes at 5 W, not trip limits.
 * No ADC samples or calibration constants are supplied by the host here. */
#pragma once
static inline unsigned probe_scale(unsigned raw, unsigned ref) {
    /* Round to nearest, ties to even, as in the offline comparison. */
    unsigned n = raw * 112u, q = n / ref, twice = 2u * (n % ref);
    return q + (twice > ref || (twice == ref && (q & 1u)));
}

static inline int probe_reference(unsigned id, unsigned identity, unsigned *f, unsigned *r) {
    unsigned forward = 52, reverse = 85;
    switch (id) {
    case 4: case 5: case 10: case 27: forward=43; reverse=58; break;
    case 9: forward=55; reverse=81; break;
    case 11: forward=55; reverse=89; break;
    case 20: forward=54; reverse=89; break;
    case 24: forward=39; reverse=58; break;
    case 26: forward=44; reverse=66; break;
    case 35:
        if (identity == 61) reverse=84;
        else if (identity != 62) return 0;
        break;
    default: if (id >= 37) return 0;
    }
    *f=forward;
    *r=reverse;
    return 1;
}

static inline int calibrate_probe(unsigned id, unsigned identity, unsigned *scan) {
    unsigned forward, reverse;
    if (!probe_reference(id,identity,&forward,&reverse)) return 0;
    /* Keep over-range signals above the valid window. Do not clamp
     * them into acceptance or independently auto-range either bridge. */
    scan[0] = probe_scale(scan[0],forward);
    scan[1] = probe_scale(scan[1],reverse);
    scan[2] = probe_scale(scan[2],forward);
    scan[3] = probe_scale(scan[3],forward);
    return 1;
}

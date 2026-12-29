"""Optional 2K sheet 15 input branch. Quasi-static, no physical calibration."""
from functools import lru_cache
from math import cos, exp, isfinite, log, pi, sqrt

LOW=1/(1/90900+1/33000)
LOAD=22100+LOW
RATIO=LOW/LOAD
TAU_MS=LOAD*1e-6  # C12 1 nF

@lru_cache(maxsize=4096)
def _dc(peak, leakage, slope):
    # Average Shockley current over one RF cycle with C12 nearly stationary.
    # Factor out the maximum exponent and solve load current by bisection.
    x=peak/slope
    log_mean=x+log(sum(exp(x*(cos(2*pi*j/256)-1)) for j in range(256))/256)
    lo,hi=0.,peak
    for _ in range(48):
        v=(lo+hi)/2
        if log_mean-v/slope > log(1+v/(LOAD*leakage)):
            lo=v
        else:
            hi=v
    return RATIO*(lo+hi)/2


@lru_cache(maxsize=32)
def _reference(leakage,slope):
    lo,hi=0.,10.
    if _dc(hi,leakage,slope)<1.5:
        raise ValueError('cannot fit drawing reference')
    for _ in range(42):
        mid=(lo+hi)/2
        if _dc(mid,leakage,slope)<1.5:
            lo=mid
        else:
            hi=mid
    return (lo+hi)/2


def envelope(watts,leakage=1e-6,slope=.04):
    if not all(map(isfinite,(watts,leakage,slope))) or watts<0 or min(leakage,slope)<=0:
        raise ValueError('invalid virtual detector')
    return _dc(_reference(leakage,slope)*sqrt(watts/50),leakage,slope)

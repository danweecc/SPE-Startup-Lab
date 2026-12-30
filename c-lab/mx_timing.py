"""Timing for the replacement guests' PBCLK-driven single conversions and PMP."""
from math import ceil


def conversion_ticks(con3, pb_div):
    if con3 & 0x8000:
        raise ValueError('Free-running ADC oscillator is outside this model')
    # TAD=2*(ADCS+1)*TPB. Count runs at SYSCLK/2.
    return (((con3 >> 8) & 31)+12)*((con3 & 255)+1)*pb_div


def cycles_ns(mode, pb_hz):
    if mode & 0x300 != 0x200:
        raise ValueError('Expected PMP master mode 2')
    read = 1+((mode >> 6)&3) + 1+((mode >> 2)&15) + (mode&3)
    return ceil(read*1e9/pb_hz), ceil((read+1)*1e9/pb_hz)

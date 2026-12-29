"""Replacement-only SP sensor reports. Optional append-only host history."""
from binascii import crc_hqx
from struct import unpack
import json
from pathlib import Path

KEYS='session gates ms episodes counter_only envelope_only paired state streak flags fresh last_ms'.split()


def decode(frame):
    if len(frame)!=36 or frame[:6]!=b'SP\x01\x21\x10\0' or crc_hqx(frame[:-2],65535)!=int.from_bytes(frame[-2:],'little'):
        raise ValueError('invalid sensor frame')
    return dict(zip(KEYS,unpack('<III4H4BI',frame[6:-2])))


def query(pair,history=None):
    """For an otherwise idle AUTO serial stream without subscriptions."""
    pos=len(pair.m.tx[1])
    pair.key(0xad)
    pair.advance(24)
    result=decode(bytes(pair.m.tx[1][pos:]))
    if history is not None:
        with Path(history).open('a',encoding='utf8') as f:
            f.write(json.dumps(dict(profile=pair.get(50),**result))+'\n')
    return result

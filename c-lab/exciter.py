"""Local CAT responder. No physical ports or RF. Power is a synthetic scale."""

from settings import SIM


def dialect(r, side):
    config = r.p.c.get(SIM + 4 * (39 + side)) & 65535
    family = (config >> 8) - r.p.c.get(SIM + 48 * 4)
    arg = config & 255
    mode = r.prefs["radios"][side]
    if (family, arg) == (4, 255):
        return 1, arg
    if (family, arg) == (1, 255) and mode == 2:
        return mode, arg
    if (family, arg) == (2, 13) and mode == 3:
        return mode, arg
    if family == 0 and mode == 4 and 0 < arg < 224 and not arg % 2:
        return mode, arg
    return 0, arg


def tick(r):
    for side in range(2):
        ch = 1 - side
        stream = r.p.tx[ch]
        pos = r.radio_cursor[side]
        mode, arg = dialect(r, side)
        if not mode or r.radio_fault == "lost":
            r.radio_cursor[side] = len(stream)
            continue
        if pos > len(stream):
            pos = 0
        for _ in range(4):
            stop = stream.find(b"\xfd" if mode == 4 else b";", pos)
            if stop < 0:
                break
            frame = bytes(stream[pos:stop])
            pos = stop + 1
            n = r.radio_power[side]
            answer = None
            value = None
            if mode == 4:
                base = bytes([254, 254, arg, 224, 20, 10])
                if frame == base:
                    answer = bytes(
                        [
                            254,
                            254,
                            224,
                            arg,
                            20,
                            10,
                            n // 100,
                            (n // 10 % 10) * 16 + n % 10,
                            253,
                        ]
                    )
                elif (
                    len(frame) == 8
                    and frame[:6] == base
                    and frame[7] % 16 < 10
                    and frame[7] // 16 < 10
                ):
                    value = frame[6] * 100 + frame[7] // 16 * 10 + frame[7] % 16
            elif frame == b"PC":
                answer = f"PC{n:03d};".encode()
            elif len(frame) == 5 and frame.startswith(b"PC") and frame[2:].isdigit():
                value = int(frame[2:])
            if answer:
                r.p.dispatch.incoming[ch].extend(answer)
            if (
                value is not None
                and (5 if mode in (2, 3) else 0) <= value <= (255 if mode == 4 else 100)
                and r.radio_fault != "ignore"
            ):
                r.radio_power[side] = value
        r.radio_cursor[side] = pos


def drive(r):
    side = r.get(41) & 1
    mode, _ = dialect(r, side)
    if r.loop_radio and r.prefs["couple"] and mode:
        return r.pa.drive * r.radio_power[side] / (255 if mode == 4 else 100)
    return r.pa.drive

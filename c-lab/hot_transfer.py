"""Closed-loop AUTO transfer tests. No hardware or serial transport."""

import csv
import sys
from concurrent.futures import ProcessPoolExecutor
from math import exp, sqrt
from active_faults import keyed
from auto_envelope import Envelope
from autonomous import catalog
from coil_driver import Winding
from transfer_retention import Transfer

CASES = {
    "unkey": (
        "fast",
        "slow",
        "ignore",
        "residual",
        "return",
        "bypass",
        "blind",
        "blind_pickup",
        "peak",
    ),
    "trip": ("slow", "ignore"),
    "spi": ("slow", "ignore"),
    "reset": ("fast", "tail", "slow", "ignore", "residual"),
    "reset_high": ("ignore",),
}
# Delay, exponential power decay constant (ms), residual drive (W).
RADIOS = {
    "fast": (0, 0, 0),
    "tail": (2, 1, 0),
    "slow": (12, 3, 0),
    "ignore": (0, 0, 10),
    "residual": (2, 1, 0.25),
    "return": (0, 0, 0),
    "peak": (12, 3, 0),
    "bypass": (0, 0, 0),
    "blind": (0, 0, 10),
    "blind_pickup": (0, 0, 10),
}


# Use real RF pickup gating rather than the continuous reference fixture.
PICKUP_CASES = {
    "unkey": (
        "blind_pickup",
        "slow",
        "ignore",
        "return",
        "bypass",
        "recover",
        "adc_only",
    ),
    "trip": ("ignore", "slow"),
    "reset": ("ignore", "slow"),
}
RADIOS.update(recover=(0, 0, 10), adc_only=(0, 0, 10))


def trial(task, *, pickup=False, rekey=False):
    i, event, radio = task
    use_counter = pickup or radio == "blind_pickup"
    r = keyed(i, register_timing=True, rf_pickup=use_counter)
    if use_counter:
        # Avoid a partial first gate masquerading as a band change.
        for _ in range(50):
            if r.divider.reset:
                break
            r.advance(1)
        assert r.divider.reset, task
        r.frequency_khz = 7100
    saved = bytes(r.m.ee)
    base = r.p.adc[2]
    plant = Envelope(r.profile)
    transfer = Transfer("high" if event == "reset_high" else "low", winding=Winding())
    bank = transfer.bank
    delay, fall, floor = RADIOS[radio]
    mute = bias = clear = command = quiet = None
    k3 = k15 = bypass_command = None
    incident = output = 0.0
    edges = 0
    gain = 1.0

    notices = 0
    first_notice = None

    def drive(t):
        if radio == "recover" and t >= 150:
            return 0.0
        if (
            radio == "bypass"
            and bypass_command is not None
            and bypass_command + 1 <= t < bypass_command + 18
        ):
            return 10.0
        if (
            radio == "return"
            and command is not None
            and command + 1 <= t < command + 18
        ):
            return 10.0
        if mute is None or t < mute + delay:
            return 10.0
        return floor + ((10 - floor) * exp(-(t - mute - delay) / fall) if fall else 0.0)

    stop = (
        3000
        if radio == "peak"
        else 1000 if radio == "ignore" and event == "unkey" else 360
    )
    if pickup:
        stop = 1000 if radio == "recover" else 360
    for tick in range(-20, stop + 1):
        t = tick / 2
        if not tick:
            assert (
                r.contacts() == 3
                and r.pad(1, 5, 1) == "L"
                and r.p.lines[1] >> 14 & 3 == 1
            ), task
            if event == "unkey":
                r.p.port[5] = 4096
            elif event == "trip":
                r.m.port[0] &= ~0x4000
            elif event.startswith("reset"):
                r.reset_cpu(1, independent=True)
        if event == "spi" and tick >= 0:
            r.wire.drop_next = True
        if pickup and tick >= 0:
            if tick >= 20 and event != "reset":
                assert r.pad(1, 5, 1) == "H" and (r.p.lines[1] >> 14 & 3) == 3, (
                    task,
                    t,
                )
            notices |= r.get(928)
            if notices and first_notice is None:
                first_notice = t
        inhibited = all(r.pad(2, 1, b) == "H" for b in (14, 15))
        if tick >= 0 and inhibited and mute is None:
            mute = t
        on = r.pad(1, 5, 1) != "H"
        if tick >= 0 and not on and bias is None:
            bias = t
        pin = r.pad(1, 3, 6)
        if tick >= 0 and pin != "H" and command is None:
            command = t
        if tick >= 0 and not r.contacts() & 1 and bypass_command is None:
            bypass_command = t
        before = len(bank.history)
        kin = bank.actual[2]
        transfer.sample(t + 10, pin, r.contacts() & 1)
        # Evaluate every transition at its own time, including bounce.
        # K15 can see the PA or the direct bypass throw, even if open.
        for at, line, value in list(bank.history)[before:]:
            edge = at - 10
            edges += 1
            if line == 2:
                if k3 is None:
                    k3 = edge
                incident = max(incident, drive(edge))
                kin = value
            else:
                if k15 is None:
                    k15 = edge
                output = max(output, drive(edge) * (10 * gain if kin else 1))
        watts = drive(t)
        if pickup:
            r.frequency_khz = (
                7100
                if watts >= 0.001 and not (radio == "adc_only" and tick >= 0)
                else 0
            )
        if tick >= 0 and watts < 0.001 and quiet is None:
            quiet = t
        gain += (float(on) - gain) * (1 - exp(-0.5 / (0.43 if on else 0.5)))
        pa = watts * 10 * gain if bank.actual[2] and bank.actual[1] else 0
        samples, amps = plant.step(
            0.5, pa, 0, 0, watts, 48, on, 1 if r.profile.identity == 61 else 2
        )
        r.m.adc[:5] = samples
        if radio != "peak":
            r.m.adc[4] = round(1023 * 1.5 * sqrt(watts / 50) / 3.3)
        if radio.startswith("blind") and tick >= 0:
            r.m.adc[4] = 0
        r.p.adc[2] = min(1023, base + amps)
        if tick >= 0 and not r.m.adc[4] and clear is None:
            clear = t
        if tick != stop:
            r.advance(1, recover=True)
    assert saved == bytes(r.m.ee), task
    if radio == "blind_pickup":
        assert len(r.divider.windows) >= 3 and all(
            w[2] > 0 for w in r.divider.windows[-3:]
        ), task

    def ms(t):
        return None if t is None else round(t, 3)

    if k15 is not None:
        assert k3 is not None and k15 > k3 + 0.5 and edges == 6, task
    result = [
        i,
        catalog()[i]["name"],
        event,
        radio,
        stop / 2,
        *map(ms, (mute, bias, quiet, clear, command, k3, k15)),
        edges,
        round(incident, 8) if k3 is not None else None,
        round(output, 8) if k15 is not None else None,
        int(bank.actual[2]) * 2 + int(bank.actual[1]),
        r.m.report()["fault"],
        r.p.report()["fault"],
    ]

    if pickup:
        result.extend([notices, first_notice, r.get(928)])
    if rekey:
        from plans import response

        assert pickup and radio == "recover" and not r.contacts() and not r.get(928)
        before = r.get(110)
        r.p.rx[1].extend(response("ICOM", 7100))
        r.advance(250)
        assert not r.contacts() and r.p.lines[1] >> 14 & 3 == 3
        ready = r.get(110)
        r.p.port[5] = 0
        trace = r.trace(240)
        permit = next((t for t, k, b, mask in trace if mask == 1), None)
        assert permit is not None and r.contacts() == 3 and r.get(110) == 3, (
            task,
            trace,
            ready,
            r.m.report(),
        )
        assert saved == bytes(r.m.ee)
        return [
            i,
            catalog()[i]["name"],
            before,
            ready,
            r.get(110),
            (permit - r.n + 240) / 2,
        ]
    return result


def rekey_trial(i):
    return trial((i, "unkey", "recover"), pickup=True, rekey=True)


def pickup_trial(task):
    return trial(task, pickup=True)


if __name__ == "__main__":
    if not __debug__:
        raise RuntimeError("Enable assertions")
    if "--rekey" in sys.argv:
        with ProcessPoolExecutor(4) as pool, open(sys.argv[1], "w", newline="") as f:
            w = csv.writer(f, lineterminator="\n")
            w.writerow("id build after_hold after_CAT after_PTT permit_ms".split())
            for row in pool.map(rekey_trial, range(37)):
                w.writerow(row)
                f.flush()
        sys.exit(0)
    pickup = "--pickup" in sys.argv
    if pickup:
        sys.argv.remove("--pickup")
    ids = range(37) if len(sys.argv) == 2 else [int(x) for x in sys.argv[2:]]
    tasks = [
        (i, e, v)
        for i in ids
        for e, vs in (PICKUP_CASES if pickup else CASES).items()
        for v in vs
    ]
    with ProcessPoolExecutor(10) as pool, open(sys.argv[1], "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(
            "id build event radio window_ms inhibit_ms bias_high_ms first_below_1mW_ms AN4_zero_ms RD6_not_high_ms K3_ms K15_ms edges peak_K3_W peak_K15_est_W final_contacts fault1 fault2".split()
            + (["notice_bits", "notice_ms", "final_notice"] if pickup else [])
        )
        for row in pool.map(pickup_trial if pickup else trial, tasks):
            w.writerow(row)
            f.flush()

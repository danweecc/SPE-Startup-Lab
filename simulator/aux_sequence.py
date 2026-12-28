"""Logic-level rail validity for the 2011 2K reference. No analog timing claims."""
from dataclasses import dataclass, replace
from itertools import permutations


@dataclass(frozen=True)
class Rails:
    aux: bool = False
    wake: bool = False
    five: bool = False
    plus: bool = False
    minus: bool = False
    logic1: bool = False
    logic2: bool = False
    reset1: bool = True
    reset2: bool = True
    drain: bool = False
    rf1: str = "Z"
    trip: bool = False

    @property
    def k4_request(self):
        return self.aux and self.wake

    @property
    def command(self):
        if not self.five or not self.logic1 or self.reset1:
            return "unknown"
        return {"H": "inhibit", "L": "release", "Z": "unknown",
                "X": "unknown"}[self.rf1]

    @property
    def bias(self):
        # U22C/D require both rails. No assumptions about saturation or
        # backfeed with a missing rail. A trip here means a valid comparator.
        if not self.plus or not self.minus:
            return "unknown"
        if self.trip and self.five and self.logic1:
            return "inhibit"
        return self.command

    @property
    def exposure(self):
        if not self.drain:
            return "no_drain"
        if self.bias == "inhibit":
            return "inhibit_command"
        return "unknown" if self.bias == "unknown" else "possible"

    def record(self):
        return (self.command, self.bias, self.exposure)


def cold_orders():
    # Arrival of +5 precedes its two regulator outputs. The two auxiliary
    # analog outputs can become valid before or after either regulator.
    for order in permutations(("five", "plus", "minus", "logic1", "logic2")):
        if order.index("five") > min(order.index("logic1"), order.index("logic2")):
            continue
        state = Rails(aux=True, wake=True)
        for stage in order:
            state = replace(state, **{stage: True})
            yield order, stage, state


def reference_cases():
    rx = Rails(aux=True, wake=True, five=True, plus=True, minus=True,
               logic1=True, logic2=True, reset1=False, reset2=False, rf1="H")
    tx = replace(rx, drain=True, rf1="L")
    return {
        "cold_reset": replace(rx, reset1=True, reset2=True, rf1="Z"),
        "standby": rx,
        "charged_standby": replace(rx, drain=True),
        "tx": tx,
        "cpu1_reset": replace(tx, reset1=True),
        "cpu2_reset": replace(tx, reset2=True),
        "cpu1_reset_trip": replace(tx, reset1=True, trip=True),
        "u13_unpowered": replace(tx, five=False),
        "plus_missing": replace(tx, plus=False),
        "minus_missing": replace(tx, minus=False),
        "minus_missing_inhibit": replace(tx, minus=False, rf1="H"),
        "logic1_missing": replace(tx, logic1=False),
        "logic2_missing": replace(tx, logic2=False),
    }


def bias_balance(rails, *, buffer_v, trip_v, diode_v=0.65, five_v=5.0):
    """2K sheet 15. Net current into the minus node in mA at TP11=0,
    Vminus=TP16, settled capacitors. Positive tends toward inhibition.
    buffer_v is U13 before D9, trip_v is U22C pin 10 after D6/D7.
    Neither Vout nor device conduction is predicted.
    """
    if not (rails.plus and rails.minus and rails.five):
        return None
    if buffer_v is None or trip_v is None:
        return None
    ref = five_v / (1 + 2.2/1.27 + 2.2/3.3)
    # R19 and R24 are 1 k each. R25 is 100 k. D8 is reverse biased
    # here. R23 and C10 cannot be omitted at arbitrary TP11 voltages.
    return trip_v - ref + max(0, buffer_v - diode_v - ref) - ref/100


def apply_rails(rig, rails):
    """Offline 2K reference between execution windows. Caller controls timing.

    Logic-only loss leaves external latches powered. Losing +5 invalidates
    the downstream logic supplies. No physical BOR thresholds are assumed.
    """
    if not rig.board.profile["rails"]:
        raise ValueError("Auxiliary rail ADC routing requires the 2K fixture")
    rig.hold_reset(0, rails.reset1 or not (rails.five and rails.logic1))
    rig.hold_reset(1, rails.reset2 or not (rails.five and rails.logic2))
    rig.p.adc[3:6] = [930 if ok else 0 for ok in (rails.plus, rails.minus, rails.five)]


def observe_rails(rig, rails):
    """Use actual simulated commands and stored rail energy for the snapshot."""
    model = rig.board.pa_model
    if model is None:
        raise ValueError("A charged supply fixture is required")
    pin = "Z" if rig.held_reset[0] or 5 not in rig.m.lines else (
        "H" if rig.m.lines[5] & 2 else "L")
    return replace(rails, rf1=pin, reset1=rig.held_reset[0], reset2=rig.held_reset[1],
                   drain=model.rail > 0)

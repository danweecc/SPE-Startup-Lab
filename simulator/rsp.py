"""Optional PA-module approximations. No assignment to a physical alarm net."""

from typing import NamedTuple


class Module(NamedTuple):
    setup: int
    rise: int
    low: float
    high: float
    amps: float


MODULES = {
    "RSP-2000-48": Module(1500, 60, 19.2, 55.2, 42 * 1.05),
    "RSP-3000-48": Module(1000, 80, 9.6, 56, 62.5),
}


def reset(q):
    q.ac_ms = q.loss_ms = q.overload_ms = 0.0
    q.limited = q.dc_ok = False
    q.latch_reason = ""


def advance(q, board, dt, spec):
    """PA AC can be interrupted with the logic supply still present."""
    if board.pa:
        q.loss_ms = 0.0
        q.ac_ms += dt
    else:
        q.loss_ms += dt
        if q.loss_ms > 10 or q.ac_ms < spec.setup:
            reset(q)
            q.loss_ms = 11.0
    q.overload_ms = q.overload_ms + dt if q.limited else 0.0
    q.limited = False
    if q.overload_ms >= 5000 and not q.cfg.continuous_limit:
        q.latch_reason = "Overload"
    if q.rail >= 57.6 and board.pa:
        q.latch_reason = "Overvoltage"
    q.enabled = bool(
        board.live
        and q.inputs.rail_requested
        and not board.alarm
        and q.ac_ms >= spec.setup
        and not q.latch_reason
    )
    q.target = q.select(board.r) if q.enabled else 0.0
    if not q.enabled:
        q.command = q.latch_reason or (
            "AC setup / absent" if q.ac_ms < spec.setup else "PA off"
        )
    if q.target:
        q.target = min(spec.high, max(spec.low, q.target))
    if q.target > q.rail:
        elapsed = min(dt, max(0.0, q.ac_ms - spec.setup))
        q.rail = min(q.target, q.rail + 48 * elapsed / spec.rise)
    else:
        import math

        decay = math.exp(-dt / q.cfg.fall) if q.cfg.fall else 0.0
        q.rail = q.target + (q.rail - q.target) * decay

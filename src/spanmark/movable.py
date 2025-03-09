"""Movable-span balance against drive capacity.

A bascule leaf is lifted by a drive that only ever sees
the imbalance between leaf and counterweight, plus wind
and trunnion friction. Screening that imbalance names
whether the drive, the balance, or the wind limit binds
before the span is asked to open in traffic.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import GRAVITY_M_S2, first_failure_state, require_positive

# Beyond this share of leaf moment, the span is treated as
# out of balance rather than merely heavy to drive.
BALANCE_LIMIT_SHARE = 0.05


def gravity_moment_knm(*, mass_tonnes: float, centre_distance_m: float) -> float:
    """Moment of a mass about the trunnion, in kilonewton-metres."""
    mass = require_positive(mass_tonnes, "mass_tonnes", max_value=100_000.0)
    distance = require_positive(centre_distance_m, "centre_distance_m", max_value=200.0)
    return round(mass * GRAVITY_M_S2 * distance, 4)


def bascule_assessment(
    *,
    leaf_mass_tonnes: float,
    leaf_centre_m: float,
    counterweight_mass_tonnes: float,
    counterweight_centre_m: float,
    wind_moment_knm: float,
    friction_moment_knm: float,
    drive_capacity_knm: float,
) -> dict[str, Any]:
    """Screen leaf balance and the drive torque it demands.

    The drive must overcome the signed imbalance in the
    worse direction, so wind and friction add to its
    magnitude rather than cancelling against it.
    """
    leaf = gravity_moment_knm(mass_tonnes=leaf_mass_tonnes, centre_distance_m=leaf_centre_m)
    counter = gravity_moment_knm(
        mass_tonnes=counterweight_mass_tonnes,
        centre_distance_m=counterweight_centre_m,
    )
    wind = require_positive(wind_moment_knm, "wind_moment_knm", max_value=1_000_000.0)
    friction = require_positive(friction_moment_knm, "friction_moment_knm", max_value=1_000_000.0)
    drive = require_positive(drive_capacity_knm, "drive_capacity_knm", max_value=10_000_000.0)
    imbalance = leaf - counter
    demand = abs(imbalance) + wind + friction
    share = abs(imbalance) / leaf
    state = first_failure_state(
        (demand > drive, "drive_capacity_exceeded"),
        (share > BALANCE_LIMIT_SHARE, "leaf_out_of_balance"),
        (demand > 0.85 * drive, "drive_margin_low"),
        ok_state="acceptable",
    )
    return {
        "leaf_moment_knm": leaf,
        "counterweight_moment_knm": counter,
        "imbalance_knm": round(imbalance, 4),
        "imbalance_share": round(share, 6),
        "drive_demand_knm": round(demand, 4),
        "state": state,
    }

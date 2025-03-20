"""Movable-span balance against drive capacity.

A bascule leaf is lifted by a drive that only ever sees
the imbalance between leaf and counterweight, plus wind
and trunnion friction. Screening that imbalance names
whether the drive, the balance, or the wind limit binds
before the span is asked to open in traffic.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    GRAVITY_M_S2,
    first_failure_state,
    require_finite_range,
    require_positive,
    weight_moment_knm,
)

# Beyond this share of leaf moment, the span is treated as
# out of balance rather than merely heavy to drive.
BALANCE_LIMIT_SHARE = 0.05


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
    leaf = weight_moment_knm(mass_tonnes=leaf_mass_tonnes, centre_distance_m=leaf_centre_m)
    counter = weight_moment_knm(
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


# A swing span whose rim bearing carries less than this
# share of dead load is rocking on its centre pivot.
MINIMUM_RIM_SHARE = 0.10


def swing_assessment(
    *,
    span_mass_tonnes: float,
    rim_bearing_share: float,
    rim_radius_m: float,
    friction_coefficient: float,
    wind_force_kn: float,
    wind_lever_m: float,
    drive_capacity_knm: float,
    opening_angle_degrees: float,
    drive_speed_degrees_min: float,
) -> dict[str, Any]:
    """Screen a swing span's rim load, drive torque, and timing.

    The rim wheels carry a stated share of dead load; their
    rolling friction acts at the rim radius, while wind acts
    at its own lever. Either can bind the drive, and a span
    that opens too slowly keeps the channel closed regardless.
    """
    mass = require_positive(span_mass_tonnes, "span_mass_tonnes", max_value=100_000.0)
    share = require_finite_range(rim_bearing_share, "rim_bearing_share", 0.0, 1.0)
    radius = require_positive(rim_radius_m, "rim_radius_m", max_value=200.0)
    friction = require_finite_range(friction_coefficient, "friction_coefficient", 0.0, 1.0)
    wind = require_finite_range(wind_force_kn, "wind_force_kn", 0.0, 1_000_000.0)
    lever = require_positive(wind_lever_m, "wind_lever_m", max_value=500.0)
    drive = require_positive(drive_capacity_knm, "drive_capacity_knm", max_value=10_000_000.0)
    angle = require_finite_range(opening_angle_degrees, "opening_angle_degrees", 0.0, 180.0)
    speed = require_positive(drive_speed_degrees_min, "drive_speed_degrees_min", max_value=90.0)
    rim_load = mass * GRAVITY_M_S2 * share
    friction_torque = rim_load * friction * radius
    wind_torque = wind * lever
    demand = friction_torque + wind_torque
    opening_minutes = angle / speed
    state = first_failure_state(
        (demand > drive, "drive_capacity_exceeded"),
        (share < MINIMUM_RIM_SHARE, "rim_bearing_unloaded"),
        (opening_minutes > 10.0, "opening_too_slow"),
        (demand > 0.85 * drive, "drive_margin_low"),
        ok_state="acceptable",
    )
    return {
        "rim_load_kn": round(rim_load, 4),
        "friction_torque_knm": round(friction_torque, 4),
        "wind_torque_knm": round(wind_torque, 4),
        "drive_demand_knm": round(demand, 4),
        "opening_minutes": round(opening_minutes, 4),
        "state": state,
    }

"""Bearing replacement: jacking a bridge to swap its bearings.

Bearings wear, seize, and walk out of position.
Replacing them means jacking the deck a few
millimetres, sliding the old bearing out, and
seating the new one level. Planning states jack
capacity, lift height, and the traffic window the
operation needs before anyone orders steel.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from spanmark.errors import ValidationError


@dataclass(frozen=True)
class BearingLine:
    """One line of bearings under a deck support."""

    code: str
    bearing_count: int
    reaction_per_bearing_kn: float
    bearing_height_mm: float
    clearance_mm: float

    def __post_init__(self) -> None:
        if not self.code.strip():
            raise ValidationError("bearing line code must not be blank")
        if self.bearing_count < 1:
            raise ValidationError("bearing count must be at least one")
        if self.reaction_per_bearing_kn <= 0.0:
            raise ValidationError("bearing reaction must be positive")
        if self.bearing_height_mm <= 0.0:
            raise ValidationError("bearing height must be positive")
        if self.clearance_mm < 0.0:
            raise ValidationError("clearance must not be negative")


def jacking_plan(
    line: BearingLine,
    *,
    jack_capacity_kn: float,
    jacks_available: int,
    safety_factor: float = 1.5,
) -> dict[str, Any]:
    """Jack capacity and lift needed to free the bearings.

    Jacks must carry the full support reaction with
    margin while the bearing is out, and the lift must
    clear the bearing height plus working room without
    cracking the deck above.
    """
    if jack_capacity_kn <= 0.0:
        raise ValidationError("jack capacity must be positive")
    if jacks_available < 1:
        raise ValidationError("at least one jack must be available")
    if safety_factor < 1.0:
        raise ValidationError("safety factor must be at least one")
    total_reaction = line.bearing_count * line.reaction_per_bearing_kn
    required_capacity = total_reaction * safety_factor
    available_capacity = jack_capacity_kn * jacks_available
    lift_needed = line.bearing_height_mm + 10.0
    if available_capacity < required_capacity:
        state = "jack_capacity_insufficient"
    elif line.clearance_mm < lift_needed:
        state = "clearance_insufficient_for_lift"
    else:
        state = "jacking_plan_feasible"
    return {
        "state": state,
        "total_reaction_kn": round(total_reaction, 4),
        "required_capacity_kn": round(required_capacity, 4),
        "available_capacity_kn": round(available_capacity, 4),
        "capacity_utilisation": round(required_capacity / available_capacity, 4),
        "lift_needed_mm": round(lift_needed, 4),
        "jacks_required": int(required_capacity // jack_capacity_kn)
        + (1 if required_capacity % jack_capacity_kn else 0),
    }


def possession_window(
    *,
    bearings_to_replace: int,
    hours_per_bearing: float,
    setup_hours: float,
    window_hours: float,
    contingency_share: float = 0.25,
) -> dict[str, Any]:
    """Whether bearing replacement fits the traffic window.

    Jacking under live traffic is the exception, not
    the plan. The possession must contain setup, the
    swaps themselves, and contingency for the bearing
    that will not slide; a window that only fits the
    optimistic arithmetic closes the road twice.
    """
    if bearings_to_replace < 1:
        raise ValidationError("bearings to replace must be at least one")
    if hours_per_bearing <= 0.0:
        raise ValidationError("hours per bearing must be positive")
    if setup_hours < 0.0:
        raise ValidationError("setup hours must not be negative")
    if window_hours <= 0.0:
        raise ValidationError("window hours must be positive")
    if not 0.0 <= contingency_share < 1.0:
        raise ValidationError("contingency share must be in [0, 1)")
    work_hours = setup_hours + bearings_to_replace * hours_per_bearing
    grossed = work_hours * (1.0 + contingency_share)
    if grossed > window_hours:
        state = "possession_window_too_short"
    elif grossed > window_hours * 0.85:
        state = "possession_window_tight"
    else:
        state = "possession_window_adequate"
    return {
        "state": state,
        "work_hours": round(work_hours, 4),
        "grossed_hours": round(grossed, 4),
        "window_hours": window_hours,
        "slack_hours": round(window_hours - grossed, 4),
        "bearings_per_window": int(
            (window_hours / (1.0 + contingency_share) - setup_hours) // hours_per_bearing
        ),
    }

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

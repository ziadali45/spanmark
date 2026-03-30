"""Movement joints: letting decks expand without tearing.

Decks grow in summer sun and shrink in winter
frost. Expansion joints absorb that movement; sized
too small they lock and crack the deck, left
unmaintained they leak chloride water onto bearings
and pier tops below.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError


def movement_range(
    *,
    deck_length_m: float,
    temperature_range_c: float,
    thermal_coefficient_per_c: float = 12e-6,
    creep_shrinkage_mm: float = 0.0,
) -> dict[str, Any]:
    """Total joint movement the deck will demand.

    Thermal movement scales with length and
    temperature swing; creep and shrinkage add a
    one-way opening that never comes back. Joint
    capacity must cover both with margin for the
    hottest day, not the average one.
    """
    if deck_length_m <= 0.0:
        raise ValidationError("deck length must be positive")
    if temperature_range_c <= 0.0:
        raise ValidationError("temperature range must be positive")
    if thermal_coefficient_per_c <= 0.0:
        raise ValidationError("thermal coefficient must be positive")
    if creep_shrinkage_mm < 0.0:
        raise ValidationError("creep shrinkage must not be negative")
    thermal_mm = deck_length_m * 1000.0 * thermal_coefficient_per_c * temperature_range_c
    total_mm = thermal_mm + creep_shrinkage_mm
    if total_mm > 300.0:
        joint_type = "modular_joint_required"
    elif total_mm > 100.0:
        joint_type = "finger_joint_suitable"
    elif total_mm > 40.0:
        joint_type = "strip_seal_suitable"
    else:
        joint_type = "asphaltic_plug_suitable"
    return {
        "state": joint_type,
        "thermal_movement_mm": round(thermal_mm, 4),
        "total_movement_mm": round(total_mm, 4),
        "required_capacity_mm": round(total_mm * 1.25, 4),
    }


def joint_gap_at_temperature(
    *,
    installed_gap_mm: float,
    installation_temp_c: float,
    current_temp_c: float,
    deck_length_m: float,
    thermal_coefficient_per_c: float = 12e-6,
) -> dict[str, Any]:
    """Expected joint gap today against the measured gap.

    A joint narrower than temperature predicts is
    locked by debris or bearing seizure; wider than
    predicted suggests the deck has crept or a bearing
    has walked. The deviation states which.
    """
    if installed_gap_mm < 0.0:
        raise ValidationError("installed gap must not be negative")
    if deck_length_m <= 0.0:
        raise ValidationError("deck length must be positive")
    movement_mm = (
        deck_length_m * 1000.0 * thermal_coefficient_per_c * (current_temp_c - installation_temp_c)
    )
    expected_gap = installed_gap_mm - movement_mm
    if expected_gap <= 0.0:
        state = "joint_closed_at_current_temperature"
    elif expected_gap < 10.0:
        state = "joint_nearly_closed"
    else:
        state = "joint_gap_healthy"
    return {
        "state": state,
        "expected_gap_mm": round(expected_gap, 4),
        "thermal_movement_since_install_mm": round(movement_mm, 4),
    }

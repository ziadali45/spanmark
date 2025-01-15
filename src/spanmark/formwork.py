"""Fresh concrete pressure on pier and abutment formwork.

Wet concrete behaves as a liquid until it stiffens, so
pour rate, temperature, and member height set the
pressure formwork ties must hold; a fast cold pour can
burst forms that held the same wall in summer.
Screening hydrostatic pressure, tie load, and pour rate
names the placing speed the forms can survive.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import first_failure_state, require_finite_range, require_positive

# Tie load beyond this share of capacity leaves no room
# for the vibrator surge that spikes local pressure.
TIE_SHARE_LIMIT = 0.85


def hydrostatic_pressure_kpa(*, concrete_density_kn_m3: float, fluid_depth_m: float) -> float:
    """Pressure at the base of the still-fluid concrete column.

    Fluid depth is the lesser of member height and the
    depth placed before initial set; slow warm pours
    stiffen below and never develop full head.
    """
    density = require_positive(concrete_density_kn_m3, "concrete_density_kn_m3", max_value=40.0)
    depth = require_positive(fluid_depth_m, "fluid_depth_m", max_value=50.0)
    return round(density * depth, 4)


def tie_load_kn(*, pressure_kpa: float, tie_spacing_x_m: float, tie_spacing_y_m: float) -> float:
    """Load on one form tie from its tributary area."""
    pressure = require_positive(pressure_kpa, "pressure_kpa", max_value=1_000.0)
    spacing_x = require_positive(tie_spacing_x_m, "tie_spacing_x_m", max_value=5.0)
    spacing_y = require_positive(tie_spacing_y_m, "tie_spacing_y_m", max_value=5.0)
    return round(pressure * spacing_x * spacing_y, 4)


def formwork_assessment(
    *,
    concrete_density_kn_m3: float,
    pour_rate_m_h: float,
    setting_time_h: float,
    member_height_m: float,
    tie_spacing_x_m: float,
    tie_spacing_y_m: float,
    tie_capacity_kn: float,
    deflection_mm: float,
    deflection_limit_mm: float,
) -> dict[str, Any]:
    """Screen pressure, tie load, and face deflection."""
    rate = require_positive(pour_rate_m_h, "pour_rate_m_h", max_value=20.0)
    setting = require_positive(setting_time_h, "setting_time_h", max_value=48.0)
    height = require_positive(member_height_m, "member_height_m", max_value=50.0)
    capacity = require_positive(tie_capacity_kn, "tie_capacity_kn", max_value=1_000.0)
    deflection = require_finite_range(deflection_mm, "deflection_mm", 0.0, 100.0)
    limit = require_positive(deflection_limit_mm, "deflection_limit_mm", max_value=100.0)
    fluid_depth = min(height, rate * setting)
    pressure = hydrostatic_pressure_kpa(
        concrete_density_kn_m3=concrete_density_kn_m3, fluid_depth_m=fluid_depth
    )
    load = tie_load_kn(
        pressure_kpa=pressure, tie_spacing_x_m=tie_spacing_x_m, tie_spacing_y_m=tie_spacing_y_m
    )
    state = first_failure_state(
        (load > capacity, "tie_capacity_exceeded"),
        (deflection > limit, "face_deflection_excessive"),
        (load / capacity > TIE_SHARE_LIMIT, "tie_load_high"),
        ok_state="acceptable",
    )
    return {
        "fluid_depth_m": round(fluid_depth, 4),
        "pressure_kpa": pressure,
        "tie_load_kn": load,
        "state": state,
    }

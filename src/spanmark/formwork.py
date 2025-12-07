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

from spanmark.validation import (
    first_failure_state,
    lookup_named_row,
    require_finite_range,
    require_positive,
    state_result,
)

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
    )
    return state_result(
        state,
        fluid_depth_m=round(fluid_depth, 4),
        pressure_kpa=pressure,
        tie_load_kn=load,
    )


# Form face material: reuses before the face marks the
# concrete, and hire-plus-repair cost per square metre
# per use in cents.
FACE_MATERIAL = (
    ("steel_panel", 100.0, 450),
    ("aluminium_panel", 80.0, 520),
    ("plywood_film_faced", 15.0, 380),
    ("timber_board", 6.0, 300),
    ("plastic_panel", 40.0, 410),
)


def formwork_reuse_economics(
    *,
    face_material: str,
    form_area_m2: float,
    planned_uses: int,
    pours_remaining: int,
    repair_share_per_use: float,
    purchase_cost_cents_per_m2: int,
) -> dict[str, Any]:
    """Whether the form face survives the pours remaining.

    Formwork is bought once and judged every pour: face
    life against planned uses, repair creeping up each
    cycle, and cost per use against hire. The remaining
    pours against face life state whether the last pier
    gets a clean face or the marks of every previous one.
    """
    area = require_positive(form_area_m2, "form_area_m2", max_value=100_000.0)
    uses = require_positive(float(planned_uses), "planned_uses", max_value=10_000.0)
    pours = require_positive(float(pours_remaining), "pours_remaining", max_value=10_000.0)
    repair = require_finite_range(repair_share_per_use, "repair_share_per_use", 0.0, 1.0)
    purchase = require_positive(
        float(purchase_cost_cents_per_m2), "purchase_cost_cents_per_m2", max_value=10_000_000.0
    )
    (_material_name, face_life, hire_rate_cents), material_known = lookup_named_row(
        FACE_MATERIAL, face_material, 2
    )
    hire_rate = float(hire_rate_cents)
    total_uses = uses + pours
    life_share_used = total_uses / face_life
    repair_cost_cents = area * purchase * repair * total_uses
    owned_cost_per_use = (area * purchase + repair_cost_cents) / total_uses
    hire_cost_total = area * hire_rate * total_uses
    reuse_verdict = first_failure_state(
        (not material_known, "face_material_unknown_plywood_assumed"),
        (total_uses > face_life, "face_life_exhausted_before_last_pour"),
        (life_share_used >= 0.85, "face_near_end_of_life_finish_risk"),
        (owned_cost_per_use > hire_cost_total / total_uses, "owning_costs_more_than_hire"),
        ok_state="formwork_reuse_economical",
    )
    reuse_result = state_result(
        reuse_verdict,
        face_material=face_material,
        face_life_uses=face_life,
        total_uses=total_uses,
        life_share_used=round(life_share_used, 4),
        owned_cost_per_use_cents=round(owned_cost_per_use, 2),
        hire_cost_total_cents=round(hire_cost_total, 2),
    )
    return reuse_result

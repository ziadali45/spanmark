"""Approach slab and transition: the bump at the bridge end.

The bridge sits on foundations; the road behind it sits on
fill that settles. The step that grows at the joint is the
bump every driver knows, and it hammers bearings and joints
with impact they were not sized for. These planning
calculations screen approach settlement and ride quality.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
    utilisation_state,
)

# Step at the joint above which impact loading and ride
# complaints both become structural findings, millimetres.
STEP_ALERT_MM = 20.0
STEP_SEVERE_MM = 40.0


def approach_step_assessment(
    *,
    fill_settlement_mm: float,
    slab_length_m: float,
    speed_kmh: float,
) -> dict[str, Any]:
    """Screen the settlement step at a bridge approach.

    The approach slab bridges the settling fill; what matters
    is the gradient the wheel meets, settlement spread over
    slab length, at the speed traffic actually crosses.
    """
    settlement = require_finite_range(fill_settlement_mm, "fill_settlement_mm", 0.0, 5_000.0)
    slab = require_positive(slab_length_m, "slab_length_m", max_value=50.0)
    speed = require_finite_range(speed_kmh, "speed_kmh", 0.0, 200.0)
    gradient_pct = settlement / (slab * 1000.0) * 100.0
    state = utilisation_state(
        settlement / STEP_SEVERE_MM,
        over_state="step_severe",
        low_margin_state="step_alert",
        alert=STEP_ALERT_MM / STEP_SEVERE_MM,
    )
    return state_result(
        state,
        settlement_mm=settlement,
        gradient_pct=round(gradient_pct, 3),
        speed_kmh=speed,
    )


def impact_factor(*, step_mm: float, speed_kmh: float) -> float:
    """Dynamic impact factor from a joint step at speed.

    A step that is a thump at walking pace is a hammer blow
    at highway speed; the factor states how much the static
    wheel load is multiplied crossing it.
    """
    step = require_finite_range(step_mm, "step_mm", 0.0, 500.0)
    speed = require_finite_range(speed_kmh, "speed_kmh", 0.0, 200.0)
    return round(1.0 + 0.01 * step * speed / 50.0, 4)


def transition_taper_length(
    *,
    differential_settlement_mm: float,
    allowable_gradient_pct: float,
    existing_taper_m: float,
    speed_kmh: float,
) -> dict[str, Any]:
    """Taper length that spreads a settlement step into a rideable grade.

    Wedge patching fails when it is too short: the same
    settlement spread over half the length is twice the
    gradient and the bump returns with a new address. The
    required taper is settlement divided by the gradient
    traffic can accept, judged against the taper actually
    built, with speed tightening what acceptable means.
    """
    settlement = require_finite_range(
        differential_settlement_mm, "differential_settlement_mm", 0.0, 5_000.0
    )
    gradient = require_positive(allowable_gradient_pct, "allowable_gradient_pct", max_value=10.0)
    existing = require_positive(existing_taper_m, "existing_taper_m", max_value=1_000.0)
    speed = require_finite_range(speed_kmh, "speed_kmh", 0.0, 200.0)
    required_m = settlement / 1_000.0 / (gradient / 100.0)
    actual_gradient_pct = settlement / (existing * 1_000.0) * 100.0
    state = first_failure_state(
        (existing < required_m, "taper_too_short_bump_will_return"),
        (speed >= 80.0 and actual_gradient_pct > 0.8 * gradient, "taper_marginal_at_speed"),
        (existing < 1.2 * required_m, "taper_margin_thin"),
        ok_state="taper_length_adequate",
    )
    return state_result(
        state,
        required_taper_m=round(required_m, 3),
        actual_gradient_pct=round(actual_gradient_pct, 4),
        taper_ratio=round(existing / required_m, 4) if required_m else 999.0,
    )

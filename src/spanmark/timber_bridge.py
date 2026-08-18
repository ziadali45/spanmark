"""Timber bridges: glulam decks and durability.

Timber stores carbon and suits short spans where
moisture is managed. Bending capacity and decay
risk state service life.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_positive_fields


def glulam_bending(
    *,
    span_m: float,
    width_mm: float,
    depth_mm: float,
    bending_strength_mpa: float = 24.0,
    uniform_load_kn_per_m: float = 10.0,
) -> dict[str, Any]:
    """Glulam beam bending capacity against uniform load.

    Section modulus from width and depth states
    moment capacity; span and load state utilisation.
    """
    require_positive_fields(
        span_m=span_m,
        width_mm=width_mm,
        depth_mm=depth_mm,
        bending_strength_mpa=bending_strength_mpa,
        uniform_load_kn_per_m=uniform_load_kn_per_m,
    )
    section_modulus_mm3 = width_mm * depth_mm**2 / 6.0
    capacity_knm = bending_strength_mpa * section_modulus_mm3 / 1e6
    demand_knm = uniform_load_kn_per_m * span_m**2 / 8.0
    utilisation = demand_knm / capacity_knm
    if utilisation > 1.0:
        state = "glulam_bending_overstressed"
    elif utilisation > 0.8:
        state = "glulam_bending_margin_thin"
    else:
        state = "glulam_bending_adequate"
    return {
        "state": state,
        "moment_capacity_knm": round(capacity_knm, 4),
        "moment_demand_knm": round(demand_knm, 4),
        "utilisation": round(utilisation, 4),
    }


def decay_risk(
    *,
    moisture_content_share: float,
    preservative_treated: bool,
    detail_ventilated: bool,
) -> dict[str, Any]:
    """Decay risk from moisture and detailing.

    Timber above twenty percent moisture decays;
    treatment and ventilation state whether the
    detail survives.
    """
    if not 0.0 <= moisture_content_share <= 0.6:
        raise ValidationError("moisture share out of range")
    score = moisture_content_share * 5.0
    if preservative_treated:
        score -= 0.4
    if detail_ventilated:
        score -= 0.3
    if score > 1.0:
        state = "decay_risk_high_redetail"
    elif score > 0.6:
        state = "decay_risk_moderate_monitor"
    else:
        state = "decay_risk_low"
    return {
        "state": state,
        "risk_score": round(score, 4),
    }

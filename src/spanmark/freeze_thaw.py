"""Freeze-thaw scaling of deck concrete in de-icing salt.

Water in concrete pores expands on freezing; without air
entrainment the surface scales away winter by winter,
exposing aggregate and then steel. Screening weighs air
content, saturation, and cycles a year against resistance.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Air content below which pore pressure has nowhere to go.
AIR_CONTENT_MIN_PCT = 4.0
# Saturation above which freezing finds no empty pores.
SATURATION_ALERT = 0.9


def freeze_thaw_assessment(
    *,
    air_content_pct: float,
    saturation_share: float,
    cycles_per_year: float,
    deicing_salt_share: float,
) -> dict[str, Any]:
    """Judge one deck concrete against freeze-thaw scaling."""
    air = require_finite_range(air_content_pct, "air_content_pct", 0.0, 15.0)
    saturation = require_finite_range(saturation_share, "saturation_share", 0.0, 1.0)
    cycles = require_positive(cycles_per_year, "cycles_per_year", max_value=365.0)
    salt = require_finite_range(deicing_salt_share, "deicing_salt_share", 0.0, 1.0)
    severity = round(cycles * saturation * (1.0 + salt), 3)
    state = first_failure_state(
        (air < AIR_CONTENT_MIN_PCT and saturation > SATURATION_ALERT, "scaling_likely"),
        (air < AIR_CONTENT_MIN_PCT and cycles > 50.0, "air_entrainment_low"),
        (saturation > SATURATION_ALERT and salt > 0.5, "salt_scaling_risk"),
    )
    return state_result(
        state,
        air_content_pct=air,
        saturation_share=saturation,
        severity_index=severity,
    )

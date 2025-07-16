"""Alkali-silica reaction in concrete aggregates.

Reactive silica in aggregate plus alkalis from cement plus
water make a gel that swells and map-cracks piers and decks
from inside. Screening weighs aggregate reactivity, cement
alkali content, and how wet the element stays in service.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_choice,
    require_finite_range,
    require_positive,
    require_share,
    state_result,
)

REACTIVITY_CLASSES = ("non_reactive", "slowly_reactive", "reactive", "highly_reactive")
# Cement alkali content, percent Na2O equivalent, above
# which low-alkali precautions stop being enough alone.
ALKALI_ALERT_PCT = 0.6
# Expansion beyond this share in prism tests marks aggregate
# that should not enter a wet bridge element.
EXPANSION_ALERT_PCT = 0.04


def alkali_silica_assessment(
    *,
    reactivity: str,
    cement_alkali_pct: float,
    cement_content_kg_m3: float,
    expansion_pct: float,
    wet_share: float,
) -> dict[str, Any]:
    """Judge one concrete mix against alkali-silica reaction."""
    checked = require_choice(reactivity, "reactivity", REACTIVITY_CLASSES)
    alkali = require_finite_range(cement_alkali_pct, "cement_alkali_pct", 0.0, 3.0)
    content = require_positive(cement_content_kg_m3, "cement_content_kg_m3", max_value=1_000.0)
    expansion = require_finite_range(expansion_pct, "expansion_pct", 0.0, 5.0)
    wet = require_share(wet_share, "wet_share")
    alkali_load = round(alkali / 100.0 * content, 3)
    reactive = checked in ("reactive", "highly_reactive")
    state = first_failure_state(
        (reactive and expansion > EXPANSION_ALERT_PCT and wet > 0.5, "reaction_likely"),
        (reactive and alkali > ALKALI_ALERT_PCT, "alkali_load_high"),
        (checked == "slowly_reactive" and wet > 0.8, "slow_reaction_wet"),
        (expansion > EXPANSION_ALERT_PCT, "expansion_measured"),
    )
    return state_result(
        state,
        reactivity=checked,
        alkali_load_kg_m3=alkali_load,
        expansion_pct=expansion,
        wet_share=wet,
    )

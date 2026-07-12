"""Asset valuation: depreciated replacement cost.

Bridge stock accounts carry depreciated replacement
cost: modern equivalent cost less condition and
obsolescence. Valuation states balance-sheet value
and renewal liability together.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_nonnegative_fields, require_positive_fields


def depreciated_value(
    *,
    replacement_cost: float,
    health_index: float,
    age_years: float,
    design_life_years: float,
) -> dict[str, Any]:
    """Depreciated replacement cost from condition and age.

    Condition depreciation follows health index; age
    caps remaining life. The lower of condition and
    age factors governs written-down value.
    """
    require_positive_fields(
        replacement_cost=replacement_cost,
        design_life_years=design_life_years,
    )
    if not 0.0 <= health_index <= 100.0:
        raise ValidationError("health index in [0, 100]")
    require_nonnegative_fields(age_years=age_years)
    condition_factor = health_index / 100.0
    age_factor = max(0.0, 1.0 - age_years / design_life_years)
    governing = min(condition_factor, max(age_factor, 0.1))
    value = replacement_cost * governing
    if governing < 0.25:
        state = "asset_near_end_of_value"
    elif governing < 0.5:
        state = "asset_half_depreciated"
    else:
        state = "asset_value_substantial"
    return {
        "state": state,
        "depreciated_value": round(value, 4),
        "condition_factor": round(condition_factor, 4),
        "age_factor": round(age_factor, 4),
        "renewal_liability": round(replacement_cost - value, 4),
    }

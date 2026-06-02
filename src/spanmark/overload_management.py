"""Overload management: overweight vehicles and enforcement.

Overweight axles consume fatigue life and deck
capacity out of proportion to count. Weigh-in-motion
statistics state enforcement value.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_nonnegative_fields, require_positive_fields


def axle_damage_factor(
    *,
    axle_load_t: float,
    standard_axle_t: float = 8.2,
) -> dict[str, Any]:
    """Pavement and deck damage factor by fourth power law.

    Damage grows with the fourth power of axle load;
    one double-weight axle does sixteen standard
    axles of harm.
    """
    require_positive_fields(axle_load_t=axle_load_t, standard_axle_t=standard_axle_t)
    factor = (axle_load_t / standard_axle_t) ** 4
    if factor > 8.0:
        state = "axle_severely_overloaded"
    elif factor > 2.0:
        state = "axle_overloaded"
    else:
        state = "axle_within_damage_budget"
    return {
        "state": state,
        "damage_factor": round(factor, 4),
        "equivalent_standard_axles": round(factor, 4),
    }


def enforcement_benefit(
    *,
    overweight_share: float,
    vehicles_per_day: float,
    average_damage_cost: float,
    enforcement_cost_per_day: float,
    deterrence_share: float = 0.6,
) -> dict[str, Any]:
    """Daily benefit of overweight enforcement at a site.

    Deterred overweight vehicles save damage cost;
    benefit against enforcement cost states whether
    a weigh station earns its staffing.
    """
    if not 0.0 <= overweight_share <= 1.0 or not 0.0 <= deterrence_share <= 1.0:
        raise ValidationError("shares must be in [0, 1]")
    require_positive_fields(vehicles_per_day=vehicles_per_day)
    require_nonnegative_fields(
        average_damage_cost=average_damage_cost,
        enforcement_cost_per_day=enforcement_cost_per_day,
    )
    daily_saving = overweight_share * vehicles_per_day * average_damage_cost * deterrence_share
    net = daily_saving - enforcement_cost_per_day
    state = "enforcement_pays" if net > 0.0 else "enforcement_not_justified_here"
    return {
        "state": state,
        "daily_damage_saving": round(daily_saving, 4),
        "net_daily_benefit": round(net, 4),
    }

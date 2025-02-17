"""Mobile crane lifts standing on the bridge deck.

Replacing bearings or launching segments often parks a
crane on the deck it is repairing, and outriggers turn
the whole machine plus load into four point loads the
slab never met in design. Screening outrigger reaction,
mat pressure, and load-chart utilisation names whether
the lift plan respects the bridge underneath it.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import first_failure_state, require_finite_range, require_positive

# Load-chart utilisation beyond this leaves no room for
# wind, dynamics, or a load weight estimated by eye.
CHART_UTILISATION_LIMIT = 0.85


def outrigger_reaction_kn(
    *, crane_weight_kn: float, load_kn: float, radius_m: float, outrigger_spacing_m: float
) -> float:
    """Worst outrigger reaction with the load at radius.

    Overturning moment from the load adds to the crane
    weight share on the loaded side; the far outriggers
    unload toward the tipping point the chart assumes.
    """
    crane = require_positive(crane_weight_kn, "crane_weight_kn", max_value=100_000.0)
    load = require_positive(load_kn, "load_kn", max_value=100_000.0)
    radius = require_positive(radius_m, "radius_m", max_value=200.0)
    spacing = require_positive(outrigger_spacing_m, "outrigger_spacing_m", max_value=30.0)
    return round((crane + load) / 4.0 + load * radius / (2.0 * spacing), 3)


def crane_lift_assessment(
    *,
    crane_weight_kn: float,
    load_kn: float,
    radius_m: float,
    outrigger_spacing_m: float,
    mat_area_m2: float,
    deck_pressure_capacity_kpa: float,
    chart_capacity_kn: float,
    wind_speed_m_s: float,
    wind_limit_m_s: float,
) -> dict[str, Any]:
    """Screen one lift against deck, chart, and wind."""
    mat = require_positive(mat_area_m2, "mat_area_m2", max_value=100.0)
    deck = require_positive(
        deck_pressure_capacity_kpa, "deck_pressure_capacity_kpa", max_value=10_000.0
    )
    chart = require_positive(chart_capacity_kn, "chart_capacity_kn", max_value=100_000.0)
    wind = require_finite_range(wind_speed_m_s, "wind_speed_m_s", 0.0, 50.0)
    limit = require_positive(wind_limit_m_s, "wind_limit_m_s", max_value=50.0)
    reaction = outrigger_reaction_kn(
        crane_weight_kn=crane_weight_kn,
        load_kn=load_kn,
        radius_m=radius_m,
        outrigger_spacing_m=outrigger_spacing_m,
    )
    pressure = reaction / mat
    utilisation = load_kn / chart
    state = first_failure_state(
        (wind > limit, "wind_above_limit"),
        (utilisation > CHART_UTILISATION_LIMIT, "chart_utilisation_high"),
        (pressure > deck, "deck_pressure_exceeded"),
        ok_state="acceptable",
    )
    return {
        "worst_outrigger_kn": reaction,
        "mat_pressure_kpa": round(pressure, 3),
        "chart_utilisation": round(utilisation, 4),
        "state": state,
    }


def tandem_lift_assessment(
    *,
    load_kn: float,
    centre_offset_share: float,
    crane_a_capacity_kn: float,
    crane_b_capacity_kn: float,
    synchronisation_error_share: float,
) -> dict[str, Any]:
    """Screen two-crane tandem lifts of one girder.

    Load shares follow the centre of gravity, not the
    plan; hoisting out of synchronisation shifts share
    to the faster crane, so each chart is checked at
    its worst credible share, not its nominal one.
    """
    load = require_positive(load_kn, "load_kn", max_value=1_000_000.0)
    offset = require_finite_range(centre_offset_share, "centre_offset_share", 0.0, 1.0)
    capacity_a = require_positive(crane_a_capacity_kn, "crane_a_capacity_kn", max_value=1_000_000.0)
    capacity_b = require_positive(crane_b_capacity_kn, "crane_b_capacity_kn", max_value=1_000_000.0)
    error = require_finite_range(
        synchronisation_error_share, "synchronisation_error_share", 0.0, 0.5
    )
    share_a = load * offset * (1.0 + error)
    share_b = load * (1.0 - offset) * (1.0 + error)
    state = first_failure_state(
        (share_a > capacity_a, "crane_a_capacity_exceeded"),
        (share_b > capacity_b, "crane_b_capacity_exceeded"),
        (max(share_a / capacity_a, share_b / capacity_b) > 0.85, "tandem_utilisation_high"),
        ok_state="acceptable",
    )
    return {
        "crane_a_load_kn": round(share_a, 4),
        "crane_b_load_kn": round(share_b, 4),
        "state": state,
    }

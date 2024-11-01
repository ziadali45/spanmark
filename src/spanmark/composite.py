"""Composite girder screening: steel and deck acting together.

A composite girder is two materials persuaded to bend as
one: concrete deck in compression, steel below in tension,
shear studs enforcing the marriage. Lose the studs and each
part bends alone at a fraction of the strength. These
planning calculations screen transformed-section demand.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_finite_range, require_positive, utilisation_state

# Modular ratio steel to concrete for short-term loading.
MODULAR_RATIO = 6.0


def transformed_width_mm(*, deck_width_mm: float, modular_ratio: float = MODULAR_RATIO) -> float:
    """Deck width expressed as equivalent steel width.

    Concrete is the softer material, so its width counts for
    a fraction in the transformed section; creep widens the
    ratio over time, which long-term checks must state.
    """
    width = require_positive(deck_width_mm, "deck_width_mm", max_value=50_000.0)
    ratio = require_finite_range(modular_ratio, "modular_ratio", 1.0, 30.0)
    return round(width / ratio, 2)


def shear_flow_kn_per_m(
    *,
    shear_kn: float,
    first_moment_m3: float,
    second_moment_m4: float,
) -> float:
    """Horizontal shear flow at the steel-concrete interface.

    The studs must transfer this flow every metre; it peaks
    near supports where shear peaks, which is why stud
    spacing tightens there.
    """
    shear = require_finite_range(shear_kn, "shear_kn", -1e7, 1e7)
    first = require_positive(first_moment_m3, "first_moment_m3", max_value=10.0)
    second = require_positive(second_moment_m4, "second_moment_m4", max_value=100.0)
    return round(abs(shear) * first / second, 2)


def stud_assessment(
    *,
    shear_flow_kn_per_m_value: float,
    stud_capacity_kn: float,
    studs_per_section: int,
    spacing_m: float,
) -> dict[str, Any]:
    """Screen shear stud spacing against interface shear flow."""
    flow = require_finite_range(shear_flow_kn_per_m_value, "shear_flow_kn_per_m", 0.0, 1e6)
    capacity = require_positive(stud_capacity_kn, "stud_capacity_kn", max_value=10_000.0)
    if studs_per_section < 1 or studs_per_section > 100:
        raise ValidationError("studs_per_section must be between 1 and 100")
    spacing = require_positive(spacing_m, "spacing_m", max_value=10.0)
    demand_per_section = flow * spacing
    section_capacity = capacity * studs_per_section
    state = utilisation_state(demand_per_section / section_capacity, over_state="studs_overloaded")
    return {
        "demand_per_section_kn": round(demand_per_section, 2),
        "section_capacity_kn": round(section_capacity, 2),
        "state": state,
    }

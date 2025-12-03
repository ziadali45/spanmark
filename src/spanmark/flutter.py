"""Deck flutter: coupled heave and torsion in wind.

A slender deck in strong wind can feed energy into coupled
vertical and torsional oscillation once wind speed passes a
critical value set by torsional frequency, deck width, and
the frequency ratio between torsion and heave. Screening
compares that critical speed with the site design wind.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_deck_width_m,
    require_finite_range,
    require_positive,
    state_result,
)

# Critical speed below this multiple of design wind leaves
# too little margin for gusts and modelling error.
MARGIN_RATIO_MIN = 1.2
# Frequency ratio below which heave and torsion couple
# readily; stiffening torsion is the usual cure.
FREQUENCY_RATIO_MIN = 1.5


def frequency_ratio(*, torsional_hz: float, heave_hz: float) -> float:
    """Torsional frequency over heave frequency."""
    torsional = require_positive(torsional_hz, "torsional_hz", max_value=20.0)
    heave = require_positive(heave_hz, "heave_hz", max_value=20.0)
    return round(torsional / heave, 4)


def critical_wind_speed_m_s(*, torsional_hz: float, deck_width_m: float, ratio: float) -> float:
    """Selberg-style critical flutter speed estimate.

    Critical speed grows with torsional frequency and deck
    width, and with how far the frequency ratio stands above
    unity: decks whose torsion and heave frequencies nearly
    coincide flutter at modest wind.
    """
    torsional = require_positive(torsional_hz, "torsional_hz", max_value=20.0)
    width = require_deck_width_m(deck_width_m)
    checked = require_finite_range(ratio, "ratio", 0.1, 10.0)
    factor = math.sqrt(max(checked**2 - 1.0, 0.0)) if checked > 1.0 else 0.0
    return round(3.7 * torsional * width * factor, 3)


def flutter_assessment(
    *,
    torsional_hz: float,
    heave_hz: float,
    deck_width_m: float,
    design_wind_m_s: float,
) -> dict[str, Any]:
    """Judge one deck against flutter at its design wind."""
    ratio = frequency_ratio(torsional_hz=torsional_hz, heave_hz=heave_hz)
    critical = critical_wind_speed_m_s(
        torsional_hz=torsional_hz, deck_width_m=deck_width_m, ratio=ratio
    )
    wind = require_positive(design_wind_m_s, "design_wind_m_s", max_value=120.0)
    margin = round(critical / wind, 4) if wind else 0.0
    state = first_failure_state(
        (critical <= wind, "flutter_below_design_wind"),
        (margin < MARGIN_RATIO_MIN, "flutter_margin_thin"),
        (ratio < FREQUENCY_RATIO_MIN, "frequencies_coupled"),
    )
    return state_result(
        state,
        frequency_ratio=ratio,
        critical_wind_m_s=critical,
        design_wind_m_s=wind,
        margin_ratio=margin,
    )


# Critical-speed gain by edge treatment: fairings streamline
# the deck edge, slots and guide vanes bleed the pressure
# difference that drives torsional oscillation.
EDGE_TREATMENT_GAIN = {
    "bluff_edge": 1.0,
    "guide_vanes": 1.12,
    "edge_fairings": 1.25,
    "central_slot": 1.35,
    "fairings_and_slot": 1.5,
}


def flutter_upgrade_assessment(
    *,
    torsional_hz: float,
    heave_hz: float,
    deck_width_m: float,
    design_wind_m_s: float,
    edge_treatment: str,
    added_damping_share: float,
    target_margin_ratio: float,
) -> dict[str, Any]:
    """Whether an edge treatment lifts flutter margin to target.

    Stiffening a deck against flutter is dear; streamlining
    its edge is not. The treatment gain applied to the
    critical speed, with added damping credited modestly,
    states whether fairings close the margin gap or the
    structure itself must change.
    """
    ratio = frequency_ratio(torsional_hz=torsional_hz, heave_hz=heave_hz)
    base_critical = critical_wind_speed_m_s(
        torsional_hz=torsional_hz, deck_width_m=deck_width_m, ratio=ratio
    )
    wind = require_positive(design_wind_m_s, "design_wind_m_s", max_value=120.0)
    damping = require_finite_range(added_damping_share, "added_damping_share", 0.0, 1.0)
    target = require_positive(target_margin_ratio, "target_margin_ratio", max_value=10.0)
    gain = EDGE_TREATMENT_GAIN.get(edge_treatment)
    treatment_known = gain is not None
    if gain is None:
        gain = 1.0
    upgraded_critical = base_critical * gain * (1.0 + 0.5 * damping)
    base_margin = base_critical / wind if wind else 0.0
    upgraded_margin = upgraded_critical / wind if wind else 0.0
    required_gain = target / base_margin if base_margin > 0.0 else 999.0
    upgrade_verdict = first_failure_state(
        (not treatment_known, "edge_treatment_unknown_no_gain_credited"),
        (upgraded_critical <= wind, "flutter_still_below_design_wind"),
        (upgraded_margin < target, "upgrade_short_of_target_margin"),
        (ratio < FREQUENCY_RATIO_MIN and gain < 1.25, "coupled_frequencies_need_more_than_vanes"),
        ok_state="flutter_upgrade_reaches_target",
    )
    upgrade_result = state_result(
        upgrade_verdict,
        edge_treatment=edge_treatment,
        treatment_gain=gain,
        base_critical_wind_m_s=base_critical,
        upgraded_critical_wind_m_s=round(upgraded_critical, 3),
        base_margin_ratio=round(base_margin, 4),
        upgraded_margin_ratio=round(upgraded_margin, 4),
        required_gain_for_target=round(required_gain, 4),
    )
    return upgrade_result

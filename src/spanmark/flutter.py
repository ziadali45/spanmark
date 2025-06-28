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
    width = require_positive(deck_width_m, "deck_width_m", max_value=100.0)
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

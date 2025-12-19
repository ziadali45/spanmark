"""Bearing pressure under spread footings.

A footing spreads pier load onto soil; eccentric load
concentrates pressure at one edge and can lift the other.
Screening finds peak and minimum pressure and compares
peak with allowable bearing capacity.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_nonnegative,
    require_positive,
    require_share,
    state_result,
)


def bearing_pressure_assessment(
    *,
    vertical_load_kn: float,
    moment_knm: float,
    footing_width_m: float,
    footing_length_m: float,
    allowable_kpa: float,
) -> dict[str, Any]:
    """Judge peak pressure and uplift under one footing."""
    load = require_positive(vertical_load_kn, "vertical_load_kn", max_value=10_000_000.0)
    moment = require_nonnegative(moment_knm, "moment_knm", max_value=10_000_000.0)
    width = require_positive(footing_width_m, "footing_width_m", max_value=100.0)
    length = require_positive(footing_length_m, "footing_length_m", max_value=100.0)
    allowable = require_positive(allowable_kpa, "allowable_kpa", max_value=10_000.0)
    eccentricity = moment / load
    average = load / (width * length)
    factor = 1.0 + 6.0 * eccentricity / width
    peak = round(average * factor, 3)
    minimum = round(average * (2.0 - factor), 3)
    state = first_failure_state(
        (peak > allowable, "bearing_overstressed"),
        (minimum < 0, "footing_uplift"),
        (eccentricity > width / 6.0, "resultant_outside_middle_third"),
        (peak > 0.85 * allowable, "bearing_margin_thin"),
    )
    return state_result(
        state,
        eccentricity_m=round(eccentricity, 4),
        average_pressure_kpa=round(average, 3),
        peak_pressure_kpa=peak,
        minimum_pressure_kpa=minimum,
    )


def footing_settlement(
    *,
    contact_pressure_kpa: float,
    soil_modulus_mpa: float,
    compressible_layer_m: float,
    allowable_settlement_mm: float,
    differential_share: float,
) -> dict[str, Any]:
    """Settlement of a footing on a compressible layer.

    Bearing capacity asks whether the soil fails; settlement
    asks whether the bridge still lines up afterwards. The
    layer compresses by pressure over modulus through its
    thickness, and the differential share is what cracks
    approach slabs and misaligns bearings, so both the total
    and the uneven part are judged.
    """
    pressure = require_positive(contact_pressure_kpa, "contact_pressure_kpa", max_value=10_000.0)
    modulus = require_positive(soil_modulus_mpa, "soil_modulus_mpa", max_value=10_000.0)
    layer = require_positive(compressible_layer_m, "compressible_layer_m", max_value=200.0)
    allowable = require_positive(
        allowable_settlement_mm, "allowable_settlement_mm", max_value=10_000.0
    )
    share = require_share(differential_share, "differential_share")
    settlement_mm = pressure / 1_000.0 / modulus * layer * 1_000.0
    differential_mm = settlement_mm * share
    state = first_failure_state(
        (settlement_mm > allowable, "settlement_beyond_allowable"),
        (differential_mm > 25.0, "differential_settlement_cracks_approach"),
        (settlement_mm > 0.8 * allowable, "settlement_margin_thin"),
        ok_state="settlement_workable",
    )
    return state_result(
        state,
        settlement_mm=round(settlement_mm, 3),
        differential_settlement_mm=round(differential_mm, 3),
        settlement_utilisation=round(settlement_mm / allowable, 4),
    )

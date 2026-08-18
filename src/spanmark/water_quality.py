"""Water quality: runoff treatment and silt control.

Deck runoff carries metals and hydrocarbons to
watercourses. Treatment efficiency and silt load
state discharge compliance.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def runoff_pollutant_load(
    *,
    deck_area_m2: float,
    annual_rainfall_mm: float,
    pollutant_concentration_mg_per_litre: float,
    treatment_efficiency_share: float = 0.0,
) -> dict[str, Any]:
    """Annual pollutant load from deck runoff.

    Rainfall over deck area at event concentrations
    states load; treatment share states residual
    discharge.
    """
    require_positive_fields(deck_area_m2=deck_area_m2, annual_rainfall_mm=annual_rainfall_mm)
    require_nonnegative_fields(
        pollutant_concentration_mg_per_litre=pollutant_concentration_mg_per_litre,
    )
    if not 0.0 <= treatment_efficiency_share <= 1.0:
        from spanmark.errors import ValidationError

        raise ValidationError("treatment efficiency must be in [0, 1]")
    runoff_litres = deck_area_m2 * annual_rainfall_mm
    gross_kg = runoff_litres * pollutant_concentration_mg_per_litre / 1e6
    discharged_kg = gross_kg * (1.0 - treatment_efficiency_share)
    if discharged_kg > 100.0:
        state = "pollutant_load_high_treatment_required"
    elif discharged_kg > 10.0:
        state = "pollutant_load_moderate"
    else:
        state = "pollutant_load_low"
    return {
        "state": state,
        "gross_load_kg_per_year": round(gross_kg, 4),
        "discharged_kg_per_year": round(discharged_kg, 4),
    }


def silt_fence_capacity(
    *,
    disturbed_area_m2: float,
    rainfall_intensity_mm_per_hour: float,
    fence_length_m: float,
) -> dict[str, Any]:
    """Silt fence loading from disturbed ground runoff.

    Runoff per metre of fence states overtopping
    risk during construction storms.
    """
    require_positive_fields(
        disturbed_area_m2=disturbed_area_m2,
        rainfall_intensity_mm_per_hour=rainfall_intensity_mm_per_hour,
        fence_length_m=fence_length_m,
    )
    runoff_litres_per_second = disturbed_area_m2 * rainfall_intensity_mm_per_hour / 3600.0
    loading = runoff_litres_per_second / fence_length_m
    if loading > 2.0:
        state = "silt_fence_overloaded_add_ponds"
    elif loading > 1.0:
        state = "silt_fence_loading_high"
    else:
        state = "silt_fence_adequate"
    return {
        "state": state,
        "runoff_litres_per_second": round(runoff_litres_per_second, 4),
        "loading_per_metre": round(loading, 4),
    }

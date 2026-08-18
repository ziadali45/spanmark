"""Air quality: construction dust and traffic emissions.

Dust from demolition and NO2 from traffic affect
neighbours. Emission rates and dispersion state
mitigation.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def dust_emission(
    *,
    activity_area_m2: float,
    wind_speed_m_s: float,
    mitigation_share: float = 0.0,
) -> dict[str, Any]:
    """Construction dust emission rate with mitigation.

    Wind lifts dust from exposed areas; damping and
    screening cut emissions by mitigation share.
    """
    require_positive_fields(activity_area_m2=activity_area_m2, wind_speed_m_s=wind_speed_m_s)
    if not 0.0 <= mitigation_share <= 1.0:
        from spanmark.errors import ValidationError

        raise ValidationError("mitigation share must be in [0, 1]")
    emission_kg_per_day = activity_area_m2 * wind_speed_m_s * 0.001 * (1.0 - mitigation_share)
    if emission_kg_per_day > 50.0:
        state = "dust_emission_high_intensify_controls"
    elif emission_kg_per_day > 10.0:
        state = "dust_emission_moderate"
    else:
        state = "dust_emission_low"
    return {
        "state": state,
        "emission_kg_per_day": round(emission_kg_per_day, 4),
    }


def traffic_emission_change(
    *,
    vehicles_per_day_before: float,
    vehicles_per_day_after: float,
    route_length_km: float,
    emission_factor_g_per_km: float = 150.0,
) -> dict[str, Any]:
    """Daily CO2 change from traffic redistribution.

    New bridges induce and redistribute trips;
    vehicle-kilometres state net emission change.
    """
    require_nonnegative_fields(
        vehicles_per_day_before=vehicles_per_day_before,
        vehicles_per_day_after=vehicles_per_day_after,
    )
    require_positive_fields(
        route_length_km=route_length_km,
        emission_factor_g_per_km=emission_factor_g_per_km,
    )
    change_vehicles = vehicles_per_day_after - vehicles_per_day_before
    change_kg_per_day = change_vehicles * route_length_km * emission_factor_g_per_km / 1000.0
    if change_kg_per_day > 1000.0:
        state = "emissions_increase_material"
    elif change_kg_per_day < -1000.0:
        state = "emissions_reduction_material"
    else:
        state = "emissions_change_minor"
    return {
        "state": state,
        "co2_change_kg_per_day": round(change_kg_per_day, 4),
    }

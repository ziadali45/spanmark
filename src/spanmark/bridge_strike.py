"""Bridge strikes: vehicles hitting low structures.

Low bridges collect strikes from overheight
vehicles. Clearance margin and strike history
state signing, protection beams, and raising
priority.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def strike_risk(
    *,
    clearance_m: float,
    strikes_per_year: float,
    traffic_vehicles_per_day: float,
) -> dict[str, Any]:
    """Strike risk category from clearance and history.

    Clearance below standard vehicle height plus a
    strike history marks bridges for protection
    beams and advance signing.
    """
    require_positive_fields(
        clearance_m=clearance_m,
        traffic_vehicles_per_day=traffic_vehicles_per_day,
    )
    require_nonnegative_fields(strikes_per_year=strikes_per_year)
    margin = clearance_m - 5.03
    if strikes_per_year >= 2.0 and margin < 0.0:
        state = "strike_hotspot_protection_beam"
    elif margin < 0.0:
        state = "low_clearance_signing_review"
    elif margin < 0.3:
        state = "clearance_tight_monitor"
    else:
        state = "clearance_adequate"
    strikes_per_million = strikes_per_year / (traffic_vehicles_per_day * 365.0) * 1e6
    return {
        "state": state,
        "clearance_margin_m": round(margin, 4),
        "strikes_per_million_vehicles": round(strikes_per_million, 4),
    }


def protection_beam_load(
    *,
    vehicle_mass_t: float,
    speed_kmh: float,
    beam_deflection_m: float = 0.2,
) -> dict[str, Any]:
    """Force a protection beam must absorb stopping a strike.

    Kinetic energy over beam deflection states mean
    force; beams sacrifice themselves so the bridge
    behind them does not.
    """
    require_positive_fields(
        vehicle_mass_t=vehicle_mass_t,
        speed_kmh=speed_kmh,
        beam_deflection_m=beam_deflection_m,
    )
    energy_kj = 0.5 * vehicle_mass_t * 1000.0 * (speed_kmh / 3.6) ** 2 / 1000.0
    mean_force_kn = energy_kj / beam_deflection_m
    if mean_force_kn > 2000.0:
        state = "beam_load_severe"
    elif mean_force_kn > 1000.0:
        state = "beam_load_high"
    else:
        state = "beam_load_ordinary"
    return {
        "state": state,
        "impact_energy_kj": round(energy_kj, 4),
        "mean_beam_force_kn": round(mean_force_kn, 4),
    }

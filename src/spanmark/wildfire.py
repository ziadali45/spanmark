"""Wildfire smoke and radiant heat at a crossing.

A fire in the valley below a bridge closes it twice: smoke
takes visibility on the deck while radiant heat works on
cables, bearings, and expansion joint seals from beneath.
Screening states smoke density at deck level from the
burning area and wind, visibility through it, and the
heat flux the underside must shrug off.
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

# Smoke extinction per unit concentration, screening value
# for aged wood smoke in the visible band.
EXTINCTION_M2_G = 4.0
# Radiant flux that softens joint seals and cable sheathing
# over an hour of exposure, kilowatts per square metre.
SEAL_FLUX_LIMIT_KW_M2 = 5.0
# Visibility below which smoke alone closes the deck,
# whatever the heat arithmetic says.
SMOKE_CLOSURE_VISIBILITY_M = 50.0


def smoke_visibility_m(*, smoke_concentration_g_m3: float) -> float:
    """Visibility through smoke of stated concentration.

    Koschmieder relation: contrast dies exponentially with
    extinction, so doubling concentration halves the
    distance a driver can pick out the parapet line.
    """
    concentration = require_positive(
        smoke_concentration_g_m3, "smoke_concentration_g_m3", max_value=10.0
    )
    return round(3.912 / (EXTINCTION_M2_G * concentration), 1)


def radiant_flux_kw_m2(
    *, fire_area_m2: float, distance_m: float, emissive_power_kw_m2: float
) -> float:
    """Radiant heat flux at the deck from a fire below.

    Flux falls with distance squared from the burning area;
    a gorge fire directly under the span is a different
    event from the same fire across the valley.
    """
    area = require_positive(fire_area_m2, "fire_area_m2", max_value=100_000_000.0)
    distance = require_positive(distance_m, "distance_m", max_value=100_000.0)
    emissive = require_positive(emissive_power_kw_m2, "emissive_power_kw_m2", max_value=1_000.0)
    view = area / (math.pi * distance**2 + area)
    return round(emissive * view, 3)


def wildfire_assessment(
    *,
    smoke_concentration_g_m3: float,
    fire_area_m2: float,
    distance_m: float,
    emissive_power_kw_m2: float,
    exposure_h: float,
) -> dict[str, Any]:
    """Screen one wildfire episode against the crossing.

    Smoke and heat close the bridge by different clocks:
    visibility fails in minutes, seals and sheathing over
    the exposure the fire keeps them cooking.
    """
    exposure = require_finite_range(exposure_h, "exposure_h", 0.0, 240.0)
    visibility = smoke_visibility_m(smoke_concentration_g_m3=smoke_concentration_g_m3)
    flux = radiant_flux_kw_m2(
        fire_area_m2=fire_area_m2,
        distance_m=distance_m,
        emissive_power_kw_m2=emissive_power_kw_m2,
    )
    heat_dose = round(flux * exposure, 2)
    state = first_failure_state(
        (visibility < SMOKE_CLOSURE_VISIBILITY_M, "smoke_closure"),
        (flux > SEAL_FLUX_LIMIT_KW_M2 and exposure > 1.0, "seal_damage_expected"),
        (flux > SEAL_FLUX_LIMIT_KW_M2, "heat_flux_high"),
        (visibility < 200.0, "smoke_restricted"),
        ok_state="fire_clear_of_crossing",
    )
    return state_result(
        state,
        visibility_m=visibility,
        radiant_flux_kw_m2=flux,
        heat_dose_kwh_m2=heat_dose,
    )

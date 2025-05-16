"""Dust storms over a crossing: sight distance and grit load.

Wind-blown dust closes a bridge twice over. Drivers lose
the far parapet first, so traffic must slow or stop while
the air is still merely brown; afterwards the deck carries
a film of abrasive grit that polishes surfacing, fouls
joint seals, and washes into drainage as sediment. The
screen states visibility from airborne concentration,
deposited mass over the deck, and how soon sweeping is due.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Extinction per unit concentration for mineral dust:
# visibility in metres is near 3,912 divided by the
# concentration in milligrams per cubic metre.
EXTINCTION_NUMERATOR = 3_912.0
# Sight distances for stopping traffic, and for speed
# restriction with warning signs, metres.
STOP_VISIBILITY_M = 50.0
RESTRICT_VISIBILITY_M = 200.0
# Deposited grit that makes sweeping due before the
# next rain washes it into the drainage, grams per m2.
SWEEP_DEPOSIT_G_M2 = 25.0


def visibility_m(*, concentration_mg_m3: float) -> float:
    """Meteorological visibility through airborne dust.

    Koschmieder's relation with a dust extinction
    coefficient: doubling the concentration halves the
    distance at which the far tower disappears.
    """
    concentration = require_positive(concentration_mg_m3, "concentration_mg_m3", max_value=1_000.0)
    return round(EXTINCTION_NUMERATOR / concentration, 1)


def deposited_kg(
    *, concentration_mg_m3: float, settling_m_s: float, duration_h: float, deck_area_m2: float
) -> float:
    """Grit settled on the deck during one storm, kilograms.

    Concentration times settling speed is a mass flux;
    over the storm duration and the deck area it becomes
    the load the sweepers and the drainage must share.
    """
    concentration = require_positive(concentration_mg_m3, "concentration_mg_m3", max_value=1_000.0)
    settling = require_finite_range(settling_m_s, "settling_m_s", 0.0, 1.0)
    duration = require_positive(duration_h, "duration_h", max_value=168.0)
    area = require_positive(deck_area_m2, "deck_area_m2", max_value=1_000_000.0)
    flux_mg_m2_s = concentration * settling
    return round(flux_mg_m2_s * duration * 3_600.0 * area / 1_000_000.0, 2)


def dust_assessment(
    *,
    concentration_mg_m3: float,
    settling_m_s: float,
    duration_h: float,
    deck_area_m2: float,
) -> dict[str, Any]:
    """Screen one dust storm for traffic and cleanup.

    Visibility decides the traffic state during the storm;
    deposit per square metre decides whether sweeping is
    due afterwards even when traffic kept moving.
    """
    sight = visibility_m(concentration_mg_m3=concentration_mg_m3)
    load = deposited_kg(
        concentration_mg_m3=concentration_mg_m3,
        settling_m_s=settling_m_s,
        duration_h=duration_h,
        deck_area_m2=deck_area_m2,
    )
    area = require_positive(deck_area_m2, "deck_area_m2", max_value=1_000_000.0)
    deposit_g_m2 = round(load * 1_000.0 / area, 2)
    state = first_failure_state(
        (sight < STOP_VISIBILITY_M, "close_to_traffic"),
        (sight < RESTRICT_VISIBILITY_M, "restrict_speed"),
        (deposit_g_m2 >= SWEEP_DEPOSIT_G_M2, "sweeping_due"),
        ok_state="dust_light",
    )
    return state_result(
        state,
        visibility_m=sight,
        deposited_kg=load,
        deposit_g_m2=deposit_g_m2,
    )

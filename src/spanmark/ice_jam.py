"""River ice jams against piers: backwater and ice load.

Breakup sends floes downstream until a pier, a bend, or a
narrow span stops them; the jam that forms raises the
river behind it and leans on whatever stopped it. Flood
levels quoted for open water say nothing about that
backwater, and a pier checked only for current drag has
never met a floe. The screen states the raised level,
the load one floe delivers, and whether the deck stays
clear of the jammed river.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    dynamic_pressure_kpa,
    first_failure_state,
    require_finite_range,
    require_positive,
    state_result,
)

# Jam roughness multiplier on open-water depth: a thick
# jam with a rough underside passes the same discharge
# only at roughly this much extra depth.
JAM_DEPTH_FACTOR = 1.6
# Ice density for floe mass and pressure, kg per m3.
ICE_DENSITY_KG_M3 = 917.0
# Freeboard to the deck soffit below which floes can
# strike girders, metres.
SOFFIT_CLEARANCE_M = 0.5


def jammed_depth_m(*, open_water_depth_m: float, jam_thickness_m: float) -> float:
    """River depth behind a jam of stated thickness.

    The jam occupies the top of the section and roughens
    what remains; depth rises by the greater of the
    roughness factor and the thickness itself.
    """
    depth = require_positive(open_water_depth_m, "open_water_depth_m", max_value=100.0)
    thickness = require_positive(jam_thickness_m, "jam_thickness_m", max_value=20.0)
    return round(max(depth * JAM_DEPTH_FACTOR, depth + thickness), 2)


def floe_load_kn(*, floe_thickness_m: float, pier_width_m: float, current_m_s: float) -> float:
    """Load one moving floe delivers to a pier face, kN.

    Stagnation pressure of the ice-water mixture on the
    submerged pier width over the floe thickness; the
    crushing strength of the ice caps it in reality, so
    this is the demand side of that comparison.
    """
    thickness = require_positive(floe_thickness_m, "floe_thickness_m", max_value=10.0)
    width = require_positive(pier_width_m, "pier_width_m", max_value=50.0)
    current = require_finite_range(current_m_s, "current_m_s", 0.0, 15.0)
    pressure = dynamic_pressure_kpa(density_kg_m3=ICE_DENSITY_KG_M3, speed_m_s=current)
    return round(pressure * width * thickness, 2)


def ice_jam_assessment(
    *,
    open_water_depth_m: float,
    jam_thickness_m: float,
    deck_soffit_height_m: float,
    pier_width_m: float,
    current_m_s: float,
) -> dict[str, Any]:
    """Screen one jam against deck level and pier load.

    Backwater reaching the soffit is the failure that
    closes the bridge; a jam that stays below it still
    leaves floe load and a raised river to inspect after.
    """
    jammed = jammed_depth_m(open_water_depth_m=open_water_depth_m, jam_thickness_m=jam_thickness_m)
    soffit = require_positive(deck_soffit_height_m, "deck_soffit_height_m", max_value=200.0)
    freeboard = round(soffit - jammed, 2)
    load = floe_load_kn(
        floe_thickness_m=jam_thickness_m, pier_width_m=pier_width_m, current_m_s=current_m_s
    )
    state = first_failure_state(
        (freeboard < 0.0, "jam_reaches_deck"),
        (freeboard < SOFFIT_CLEARANCE_M, "floes_strike_girders"),
        (jammed - open_water_depth_m > 2.0, "backwater_flooding"),
        ok_state="jam_below_deck",
    )
    return state_result(
        state,
        jammed_depth_m=jammed,
        freeboard_m=freeboard,
        floe_load_kn=load,
    )

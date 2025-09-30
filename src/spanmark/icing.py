"""Ice accretion on cables and deck furniture.

Freezing rain and rime build ice on stays, hangers, and
parapets; the ice adds dead load the cable was not
tensioned for, changes its aerodynamic shape, and then
sheds in slabs onto the carriageway below. Screening
states the accreted thickness from the storm, the extra
cable load, and whether shedding threatens traffic.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.galloping import SCRUTON_ALERT
from spanmark.validation import (
    GRAVITY_M_S2,
    first_failure_state,
    require_finite_range,
    require_positive,
    require_share,
    state_result,
)

ICE_DENSITY_KG_M3 = 900.0
# Accretion beyond this radial thickness, millimetres,
# is the design ice case for most temperate crossings.
DESIGN_ICE_MM = 25.0
# Shed slabs falling from above this height reach the deck
# with energy that closes lanes, whatever their size.
SHED_HEIGHT_ALERT_M = 20.0


def accreted_thickness_mm(
    *, precipitation_mm_h: float, duration_h: float, collection_efficiency: float
) -> float:
    """Radial ice thickness from a freezing-rain storm.

    Only the share of precipitation the cable actually
    intercepts freezes on it; collection efficiency carries
    the wind and droplet size the screening cannot see.
    """
    rate = require_finite_range(precipitation_mm_h, "precipitation_mm_h", 0.0, 100.0)
    hours = require_finite_range(duration_h, "duration_h", 0.0, 240.0)
    efficiency = require_share(collection_efficiency, "collection_efficiency")
    return round(rate * hours * efficiency, 2)


def cable_ice_load_kn_m(*, cable_diameter_mm: float, ice_thickness_mm: float) -> float:
    """Ice weight per metre of cable, kilonewtons per metre.

    The ice annulus area grows with the square of the
    accreted radius, so the second 25 mm weighs far more
    than the first.
    """
    diameter = require_positive(cable_diameter_mm, "cable_diameter_mm", max_value=2_000.0)
    thickness = require_finite_range(ice_thickness_mm, "ice_thickness_mm", 0.0, 500.0)
    radius_m = diameter / 2000.0
    outer_m = radius_m + thickness / 1000.0
    area_m2 = math.pi * (outer_m**2 - radius_m**2)
    return round(area_m2 * ICE_DENSITY_KG_M3 * GRAVITY_M_S2 / 1000.0, 4)


def _storm_ice(
    cable_diameter_mm: float,
    precipitation_mm_h: float,
    duration_h: float,
    collection_efficiency: float,
) -> tuple[float, float]:
    thickness = accreted_thickness_mm(
        precipitation_mm_h=precipitation_mm_h,
        duration_h=duration_h,
        collection_efficiency=collection_efficiency,
    )
    load = cable_ice_load_kn_m(cable_diameter_mm=cable_diameter_mm, ice_thickness_mm=thickness)
    return thickness, load


def accretion_assessment(
    *,
    cable_diameter_mm: float,
    precipitation_mm_h: float,
    duration_h: float,
    collection_efficiency: float,
    cable_dead_load_kn_m: float,
    height_above_deck_m: float,
    temperature_c: float,
) -> dict[str, Any]:
    """Screen a freezing storm over one cable.

    Ice load is judged against the cable's own dead load:
    a light hanger carrying its weight again in ice is a
    different structure, and shedding from height is the
    traffic hazard that closes the bridge first.
    """
    dead = require_positive(cable_dead_load_kn_m, "cable_dead_load_kn_m", max_value=1_000.0)
    height = require_finite_range(height_above_deck_m, "height_above_deck_m", 0.0, 500.0)
    temperature = require_finite_range(temperature_c, "temperature_c", -60.0, 60.0)
    thickness, ice_load = _storm_ice(
        cable_diameter_mm, precipitation_mm_h, duration_h, collection_efficiency
    )
    load_share = ice_load / dead
    state = first_failure_state(
        (temperature > 2.0 and thickness > 0, "shedding_imminent"),
        (load_share > 1.0, "ice_load_exceeds_dead"),
        (thickness > DESIGN_ICE_MM and height > SHED_HEIGHT_ALERT_M, "shed_hazard"),
        (thickness > DESIGN_ICE_MM, "design_ice_exceeded"),
        (load_share > 0.5, "ice_load_significant"),
        ok_state="ice_acceptable",
    )
    return state_result(
        state,
        ice_thickness_mm=thickness,
        ice_load_kn_m=ice_load,
        ice_load_share=round(load_share, 4),
        iced_diameter_mm=round(cable_diameter_mm + 2.0 * thickness, 1),
    )


def deicing_assessment(
    *,
    ice_thickness_mm: float,
    cable_length_m: float,
    heater_power_kw_m: float,
    melt_window_h: float,
) -> dict[str, Any]:
    """Screen resistive de-icing against the melt window.

    Melting ice takes latent heat before any temperature
    rise; the heater must supply it for the whole accreted
    mass inside the window before traffic returns, or the
    cable sheds on its own schedule instead.
    """
    thickness = require_finite_range(ice_thickness_mm, "ice_thickness_mm", 0.0, 500.0)
    length = require_positive(cable_length_m, "cable_length_m", max_value=100_000.0)
    power = require_positive(heater_power_kw_m, "heater_power_kw_m", max_value=100.0)
    window = require_positive(melt_window_h, "melt_window_h", max_value=240.0)
    # Slab approximation over a nominal 200 mm cable face:
    # mass per metre from thickness times face width.
    mass_kg_m = thickness / 1000.0 * 0.2 * ICE_DENSITY_KG_M3
    latent_kj_kg = 334.0
    energy_kwh = mass_kg_m * length * latent_kj_kg / 3600.0
    available_kwh = power * length * window
    melt_hours = energy_kwh / (power * length) if power * length else float("inf")
    state = first_failure_state(
        (thickness == 0, "no_ice_to_melt"),
        (melt_hours > window, "heater_undersized"),
        (melt_hours > window * 0.8, "melt_window_tight"),
        ok_state="deicing_adequate",
    )
    return state_result(
        state,
        ice_mass_kg=round(mass_kg_m * length, 1),
        melt_energy_kwh=round(energy_kwh, 2),
        available_energy_kwh=round(available_kwh, 2),
        melt_hours=round(melt_hours, 2),
    )


def galloping_assessment(
    *,
    cable_diameter_mm: float,
    precipitation_mm_h: float,
    duration_h: float,
    collection_efficiency: float,
    wind_speed_m_s: float,
    scruton_number: float,
) -> dict[str, Any]:
    """Screen iced-cable galloping in steady wind.

    Ice turns a round cable into a wing section; with low
    structural damping the wind feeds energy into large
    slow oscillations that fatigue anchorages. Scruton
    number carries the damping the screening cannot see.
    """
    wind = require_finite_range(wind_speed_m_s, "wind_speed_m_s", 0.0, 80.0)
    scruton = require_positive(scruton_number, "scruton_number", max_value=1_000.0)
    thickness, _load = _storm_ice(
        cable_diameter_mm, precipitation_mm_h, duration_h, collection_efficiency
    )
    iced_diameter = cable_diameter_mm + 2.0 * thickness
    reduced_velocity = wind / max(iced_diameter / 1000.0, 0.01)
    state = first_failure_state(
        (thickness == 0, "no_ice_no_galloping"),
        (scruton < SCRUTON_ALERT and wind > 8.0, "galloping_likely"),
        (scruton < 20.0 and wind > 12.0, "galloping_possible"),
        ok_state="galloping_unlikely",
    )
    return state_result(
        state,
        ice_thickness_mm=thickness,
        iced_diameter_mm=round(iced_diameter, 1),
        reduced_velocity=round(reduced_velocity, 2),
    )

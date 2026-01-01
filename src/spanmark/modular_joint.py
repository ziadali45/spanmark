"""Modular expansion joints with multiple sealed gaps.

Large movements are shared across several gaps between
centre beams, each sealed by a rubber gland that must
stay watertight from fully closed to fully open. When
support bars wear, gaps share movement unevenly, one
gland overstretches, and the joint leaks onto bearings
below. Screening movement per gap, gland strain, and
wheel impact on centre beams names the failure order.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    lookup_table_value,
    require_cents,
    require_count,
    require_finite_range,
    require_positive,
    verdict_result,
)

# Gland strain beyond this at full opening tears the
# rubber from its edge beams in cold weather.
GLAND_STRAIN_LIMIT = 0.6
# Gap opening beyond this drops bicycle tyres and
# startles motorcyclists into the parapet.
GAP_OPENING_LIMIT_MM = 80.0


def movement_per_gap_mm(
    *, total_movement_mm: float, gap_count: int, unevenness_factor: float
) -> float:
    """Worst gap movement with uneven sharing allowed for.

    Control springs are meant to equalise gaps; worn or
    broken springs let one gap take movement its gland
    was never moulded to survive.
    """
    total = require_positive(total_movement_mm, "total_movement_mm", max_value=2_000.0)
    gaps = require_count(gap_count, "gap_count", max_count=20)
    uneven = require_finite_range(unevenness_factor, "unevenness_factor", 1.0, 3.0)
    return round(total / gaps * uneven, 4)


def gland_strain(*, gap_opening_mm: float, gland_free_width_mm: float) -> float:
    """Rubber gland extension over its free width at opening."""
    opening = require_positive(gap_opening_mm, "gap_opening_mm", max_value=500.0)
    free = require_positive(gland_free_width_mm, "gland_free_width_mm", max_value=500.0)
    return round(opening / free, 4)


def modular_joint_assessment(
    *,
    total_movement_mm: float,
    gap_count: int,
    unevenness_factor: float,
    installed_gap_mm: float,
    gland_free_width_mm: float,
    centre_beam_span_m: float,
    wheel_load_kn: float,
    beam_capacity_kn: float,
) -> dict[str, Any]:
    """Screen a modular joint at its widest winter opening."""
    installed = require_positive(installed_gap_mm, "installed_gap_mm", max_value=500.0)
    span = require_positive(centre_beam_span_m, "centre_beam_span_m", max_value=20.0)
    wheel = require_positive(wheel_load_kn, "wheel_load_kn", max_value=500.0)
    capacity = require_positive(beam_capacity_kn, "beam_capacity_kn", max_value=5_000.0)
    per_gap = movement_per_gap_mm(
        total_movement_mm=total_movement_mm,
        gap_count=gap_count,
        unevenness_factor=unevenness_factor,
    )
    opening = installed + per_gap / 2.0
    strain = gland_strain(gap_opening_mm=opening, gland_free_width_mm=gland_free_width_mm)
    beam_load = wheel * span / 4.0
    return verdict_result(
        (opening > GAP_OPENING_LIMIT_MM, "gap_opening_excessive"),
        (strain > GLAND_STRAIN_LIMIT, "gland_strain_high"),
        (beam_load > capacity, "centre_beam_overloaded"),
        movement_per_gap_mm=per_gap,
        maximum_gap_opening_mm=round(opening, 4),
        gland_strain=strain,
        centre_beam_moment_knm=round(beam_load, 4),
    )


def plough_assessment(
    *,
    beam_height_above_deck_mm: float,
    plough_speed_kmh: float,
    impact_capacity_kn: float,
    blade_mass_kg: float,
    spring_rate_kn_mm: float,
    deflection_mm: float,
) -> dict[str, Any]:
    """Screen snowplough strikes on raised centre beams.

    A beam standing proud of the deck catches plough
    blades all winter; spring trip force and impact
    capacity decide whether the blade rides over or
    tears the beam from its supports.
    """
    height = require_finite_range(
        beam_height_above_deck_mm, "beam_height_above_deck_mm", -50.0, 100.0
    )
    speed = require_positive(plough_speed_kmh, "plough_speed_kmh", max_value=100.0)
    capacity = require_positive(impact_capacity_kn, "impact_capacity_kn", max_value=10_000.0)
    mass = require_positive(blade_mass_kg, "blade_mass_kg", max_value=10_000.0)
    spring = require_positive(spring_rate_kn_mm, "spring_rate_kn_mm", max_value=100.0)
    deflection = require_positive(deflection_mm, "deflection_mm", max_value=500.0)
    trip_force = spring * deflection
    kinetic = 0.5 * mass * (speed / 3.6) ** 2 / 1_000.0
    return verdict_result(
        (height > 10.0, "beam_proud_of_deck"),
        (trip_force > capacity, "trip_force_exceeds_capacity"),
        (kinetic > capacity * deflection / 1_000.0, "impact_energy_excessive"),
        trip_force_kn=round(trip_force, 4),
        blade_kinetic_energy_kj=round(kinetic, 4),
    )


# Support bar bearing material and its wear rate under
# wheel passages, millimetres per million axles: the bar
# slides in its box every thermal cycle and every axle
# strikes the centre beam it carries.
SUPPORT_WEAR_RATE = {
    "ptfe_pad": 0.4,
    "bronze_bush": 0.9,
    "steel_on_steel": 2.5,
    "nylon_pad": 1.2,
}
# Vertical play at the centre beam that starts audible
# hammering under traffic, millimetres.
CENTRE_BEAM_PLAY_ALERT_MM = 3.0


def support_bar_assessment(
    *,
    bearing_material: str,
    years_in_service: float,
    axles_per_day: int,
    measured_play_mm: float,
    allowable_play_mm: float,
    replacement_cost_cents: int,
) -> dict[str, Any]:
    """Support bar wear, centre beam play, and remaining life.

    Wear is passages, not years: a quiet bridge and a
    motorway joint age differently in the same decade.
    Measured play against allowable states today's state;
    wear rate against the gap states how long is left
    before hammering starts loosening the edge beams.
    """
    rate, known = lookup_table_value(SUPPORT_WEAR_RATE, bearing_material, "steel_on_steel")
    years = require_finite_range(years_in_service, "years_in_service", 0.0, 200.0)
    axles = require_count(axles_per_day, "axles_per_day", max_count=1_000_000, min_count=0)
    play = require_finite_range(measured_play_mm, "measured_play_mm", 0.0, 100.0)
    allowable = require_positive(allowable_play_mm, "allowable_play_mm", max_value=100.0)
    cost = require_cents(replacement_cost_cents, "replacement_cost_cents")
    passages_millions = axles * 365.0 * years / 1_000_000.0
    predicted_wear_mm = rate * passages_millions
    wear_per_year_mm = rate * axles * 365.0 / 1_000_000.0
    remaining_years = (allowable - play) / wear_per_year_mm if wear_per_year_mm > 0 else 999.0
    return verdict_result(
        (not known, "bearing_material_unknown_steel_assumed"),
        (play >= allowable, "centre_beam_play_excessive"),
        (play > CENTRE_BEAM_PLAY_ALERT_MM, "centre_beam_hammering"),
        (remaining_years < 2.0, "support_bars_due_within_two_years"),
        (predicted_wear_mm > play * 2.0 and play > 0, "wear_faster_than_measured_play"),
        ok_state="support_bars_serviceable",
        bearing_material=bearing_material,
        predicted_wear_mm=round(predicted_wear_mm, 3),
        measured_play_mm=play,
        remaining_years=round(min(remaining_years, 999.0), 2),
        replacement_cost_cents=cost,
    )


# Impact noise rise over smooth deck, decibels, by joint
# furniture condition: a flush gland is a thump, a raised
# centre beam is a drum every axle plays.
JOINT_NOISE_RISE_DB = {
    "flush_gland": 2.0,
    "aged_gland": 5.0,
    "raised_beam": 9.0,
    "loose_beam": 14.0,
}
# Night noise at the nearest facade beyond this level
# brings complaints that end in speed restrictions.
NIGHT_NOISE_LIMIT_DB = 55.0


def joint_noise_assessment(
    *,
    furniture_condition: str,
    speed_kmh: float,
    axles_per_hour_night: int,
    distance_to_facade_m: float,
    background_db: float,
    vertical_step_mm: float,
) -> dict[str, Any]:
    """Screen expansion joint impact noise at night.

    A joint is the loudest metre of the bridge: each
    axle strikes the gap, and at night the thump carries
    to facades that daytime traffic masks. Speed raises
    impact energy, distance softens it by spreading,
    and a vertical step turns rolling into hammering
    regardless of the gland's age. Axle count states
    how often the facade is woken, not just how loud
    each waking is.
    """
    rise, known = lookup_table_value(JOINT_NOISE_RISE_DB, furniture_condition, "loose_beam")
    speed = require_finite_range(speed_kmh, "speed_kmh", 0.0, 200.0)
    axles = require_count(axles_per_hour_night, "axles_per_hour_night", max_count=100_000)
    distance = require_positive(distance_to_facade_m, "distance_to_facade_m", max_value=10_000.0)
    background = require_finite_range(background_db, "background_db", 0.0, 120.0)
    step = require_finite_range(vertical_step_mm, "vertical_step_mm", 0.0, 200.0)
    speed_term = 20.0 * (speed / 80.0 - 1.0) if speed > 0.0 else -20.0
    distance_term = -20.0 * (distance / 25.0) ** 0.5 + 20.0
    step_term = min(step * 0.8, 12.0)
    facade_db = background + rise + speed_term + distance_term + step_term
    events_per_minute = axles / 60.0
    return verdict_result(
        (not known, "furniture_condition_unknown_loose_assumed"),
        (step >= 10.0, "vertical_step_hammering_repair_first"),
        (facade_db > NIGHT_NOISE_LIMIT_DB + 10.0, "night_noise_severe_restrict_speed"),
        (facade_db > NIGHT_NOISE_LIMIT_DB, "night_noise_over_limit"),
        (events_per_minute > 20.0 and facade_db > 50.0, "frequent_night_impacts"),
        ok_state="joint_noise_tolerable",
        furniture_condition=furniture_condition,
        facade_noise_db=round(facade_db, 2),
        noise_rise_db=rise,
        step_term_db=round(step_term, 2),
        events_per_minute=round(events_per_minute, 2),
    )

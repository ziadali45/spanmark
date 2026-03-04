"""Seismic response screening: spectrum, base shear, ductility.

An earthquake asks a bridge one question in several dialects:
how hard the ground accelerates at the structure's period, how
much force that becomes at the piers, how far the deck travels,
and whether the columns can bend through that travel without
losing the span. These screening calculations keep the dialects
consistent with each other; a site-specific spectrum and a
nonlinear model remain the design tools.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import (
    GRAVITY_M_S2,
    natural_period_s,
    require_finite_range,
    require_nonnegative,
    require_positive,
    require_share,
    verdict_result,
)


def _spectral_input(spectral_acceleration: float) -> float:
    """Spectral acceleration handed between seismic screens, in g.

    Base shear and displacement demand consume the same
    spectrum ordinate; bounding it once keeps a value one
    screen accepts from being rejected by the next.
    """
    return require_nonnegative(spectral_acceleration, "spectral_acceleration_g", max_value=5.0)


# Ductility demand beyond this on ordinary reinforced concrete
# columns consumes the confinement detailing faster than it can
# be inspected back to health after the event.
DUCTILITY_ALERT = 4.0


def spectral_acceleration_g(
    *, peak_ground_acceleration_g: float, period_s: float, soil_factor: float
) -> float:
    """Design spectral acceleration at one period, in units of g.

    Short-period structures ride the amplified plateau; beyond
    the corner period the spectrum falls with period, which is
    the whole argument for isolation bearings that lengthen it.
    """
    pga = require_finite_range(peak_ground_acceleration_g, "peak_ground_acceleration_g", 0.0, 2.0)
    period = require_positive(period_s, "period_s", max_value=20.0)
    soil = require_finite_range(soil_factor, "soil_factor", 0.5, 2.5)
    plateau = 2.5 * pga * soil
    corner_s = 0.6
    if period <= corner_s:
        return round(plateau, 4)
    return round(plateau * corner_s / period, 4)


def base_shear_kn(*, seismic_weight_kn: float, spectral_acceleration: float) -> float:
    """Lateral force the piers and foundations must resist, in kN."""
    weight = require_positive(seismic_weight_kn, "seismic_weight_kn", max_value=10_000_000.0)
    acceleration = _spectral_input(spectral_acceleration)
    return round(weight * acceleration, 1)


def displacement_demand_mm(*, spectral_acceleration: float, period_s: float) -> float:
    """Deck displacement the spectrum implies at this period, in mm.

    Acceleration and displacement trade through period squared,
    so the isolation that cuts force by lengthening period pays
    for it in travel the bearings and joints must accommodate.
    """
    acceleration = _spectral_input(spectral_acceleration)
    period = require_positive(period_s, "period_s", max_value=20.0)
    metres = acceleration * GRAVITY_M_S2 * (period / (2.0 * math.pi)) ** 2
    return round(metres * 1000.0, 2)


def ductility_demand(displacement_mm: float, yield_displacement_mm: float) -> float:
    """Travel demanded as a multiple of the yield travel.

    Below one the columns stay elastic and the earthquake is a
    story; above it the concrete and confinement steel spend
    themselves to keep the span seated.
    """
    displacement = require_finite_range(displacement_mm, "displacement_mm", 0.0, 10_000.0)
    yield_mm = require_positive(yield_displacement_mm, "yield_displacement_mm", max_value=5_000.0)
    return round(displacement / yield_mm, 3)


def isolated_period_s(*, mass_tonnes: float, isolator_stiffness_kn_per_m: float) -> float:
    """Period of a deck floating on isolation bearings, in seconds."""
    period = natural_period_s(
        mass_tonnes=mass_tonnes, stiffness_kn_per_m=isolator_stiffness_kn_per_m
    )
    return round(period, 3)


def seismic_assessment(
    *,
    peak_ground_acceleration_g: float,
    period_s: float,
    soil_factor: float,
    seismic_weight_kn: float,
    yield_displacement_mm: float,
    seat_width_mm: float,
) -> dict[str, Any]:
    """Screen one bridge against the design earthquake.

    Force, travel, ductility, and seat width are judged in one
    pass because they trade against each other: the stiff pier
    that shrugs off force may demand ductility it does not
    have, and the flexible deck that spares the columns must
    still land on its seat when the shaking stops.
    """
    seat = require_positive(seat_width_mm, "seat_width_mm", max_value=10_000.0)
    spectrum = spectral_acceleration_g(
        peak_ground_acceleration_g=peak_ground_acceleration_g,
        period_s=period_s,
        soil_factor=soil_factor,
    )
    shear = base_shear_kn(seismic_weight_kn=seismic_weight_kn, spectral_acceleration=spectrum)
    displacement = displacement_demand_mm(spectral_acceleration=spectrum, period_s=period_s)
    ductility = ductility_demand(displacement, yield_displacement_mm)
    return verdict_result(
        (displacement > seat, "unseating_risk"),
        (ductility > DUCTILITY_ALERT, "ductility_alert"),
        (ductility > 1.0, "yielding_expected"),
        ok_state="elastic",
        spectral_acceleration_g=spectrum,
        base_shear_kn=shear,
        displacement_demand_mm=displacement,
        seat_width_mm=seat,
        ductility_demand=ductility,
    )


def damping_reduction_factor(damping_ratio: float) -> float:
    """Spectrum scale for damping above the standard 5 percent.

    Isolation bearings buy response reduction twice: once by
    lengthening the period, once by dissipating energy. This
    factor prices the second purchase, with diminishing
    returns past about 30 percent damping.
    """
    ratio = require_finite_range(damping_ratio, "damping_ratio", 0.01, 0.5)
    return round(math.sqrt(0.05 / ratio), 4) if ratio > 0.05 else 1.0


def isolation_assessment(
    *,
    mass_tonnes: float,
    isolator_stiffness_kn_per_m: float,
    damping_ratio: float,
    peak_ground_acceleration_g: float,
    soil_factor: float,
    seismic_weight_kn: float,
    displacement_capacity_mm: float,
) -> dict[str, Any]:
    """Screen an isolated deck: period, damped spectrum, travel.

    The isolator must have travel for the displacement its own
    flexibility invites; a bearing that runs out of travel
    mid-earthquake becomes a very stiff, very surprised pier.
    """
    capacity = require_positive(
        displacement_capacity_mm, "displacement_capacity_mm", max_value=5_000.0
    )
    period = isolated_period_s(
        mass_tonnes=mass_tonnes, isolator_stiffness_kn_per_m=isolator_stiffness_kn_per_m
    )
    spectrum = spectral_acceleration_g(
        peak_ground_acceleration_g=peak_ground_acceleration_g,
        period_s=period,
        soil_factor=soil_factor,
    )
    reduction = damping_reduction_factor(damping_ratio)
    damped = round(spectrum * reduction, 4)
    displacement = displacement_demand_mm(spectral_acceleration=damped, period_s=period)
    return verdict_result(
        (displacement > capacity, "travel_exceeded"),
        ok_state="acceptable",
        isolated_period_s=period,
        spectral_acceleration_g=spectrum,
        damping_reduction_factor=reduction,
        damped_spectral_acceleration_g=damped,
        base_shear_kn=base_shear_kn(
            seismic_weight_kn=seismic_weight_kn, spectral_acceleration=damped
        ),
        displacement_demand_mm=displacement,
        displacement_capacity_mm=capacity,
    )


def retrofit_benefit(
    *,
    ductility_before: float,
    ductility_after: float,
    unseating_share_before: float,
    unseating_share_after: float,
    retrofit_cost_cents: int,
    replacement_cents: int,
    annual_earthquake_probability: float,
    horizon_years: float,
) -> dict[str, Any]:
    """Expected loss avoided by a seismic retrofit, priced.

    A retrofit is bought against an earthquake that may not
    arrive inside the planning horizon, so its benefit is an
    expectation, not a saving: the annual probability of the
    design event, compounded over the horizon, times the
    share of replacement value the retrofit stops the event
    from destroying. Ductility and unseating are combined
    because they destroy differently — a column that yields
    beyond its confinement is a repair, a span off its seat
    is a replacement — and a scheme that fixes one while
    ignoring the other claims credit it has not earned. The
    benefit-cost ratio is reported beside the probability
    that the earthquake arrives at all, because a ratio
    above one built on a near-certain event and the same
    ratio built on a rare one are different decisions wearing
    the same number, and owners deserve to see which they
    are being asked to fund.
    """
    before = require_finite_range(ductility_before, "ductility_before", 0.0, 20.0)
    after = require_finite_range(ductility_after, "ductility_after", 0.0, 20.0)
    probability = require_finite_range(
        annual_earthquake_probability, "annual_earthquake_probability", 0.0, 1.0
    )
    horizon = require_positive(horizon_years, "horizon_years", max_value=200.0)
    damage_before = min(1.0, 0.15 * max(0.0, before - 1.0) + unseating_share_before)
    damage_after = min(1.0, 0.15 * max(0.0, after - 1.0) + unseating_share_after)
    event_probability = 1.0 - (1.0 - probability) ** horizon
    avoided = event_probability * (damage_before - damage_after) * replacement_cents
    ratio = avoided / retrofit_cost_cents if retrofit_cost_cents else 0.0
    return verdict_result(
        (damage_after >= damage_before, "retrofit_does_not_reduce_damage"),
        (ratio >= 1.0, "expected_benefit_covers_cost"),
        (ratio >= 0.5, "benefit_partial_life_safety_case"),
        ok_state="expected_benefit_well_below_cost",
        damage_share_before=round(damage_before, 4),
        damage_share_after=round(damage_after, 4),
        event_probability_in_horizon=round(event_probability, 4),
        expected_avoided_loss_cents=round(avoided),
        benefit_cost_ratio=round(ratio, 4),
    )


def post_event_readiness(
    *,
    bridges_in_hazard_zone: int,
    bridges_with_post_event_plan: int,
    inspection_teams_available: int,
    bridges_per_team_per_day: float,
    priority_routes_bridges: int,
) -> dict[str, Any]:
    """Whether the network can be assessed after an earthquake.

    The hours after an event decide whether damaged
    bridges carry rescue traffic or collapse under it,
    and the binding constraint is inspection throughput:
    bridges divided by teams and rate states the days
    until the network is known. Priority-route bridges
    come first, so their clearance time is the number
    emergency planning actually needs. Plans without
    teams are paper; teams without plans inspect in
    the order they happen to arrive.
    """
    zone = require_finite_range(
        float(bridges_in_hazard_zone), "bridges_in_hazard_zone", 1.0, 1_000_000.0
    )
    planned = require_finite_range(
        float(bridges_with_post_event_plan), "bridges_with_post_event_plan", 0.0, 1_000_000.0
    )
    teams = require_finite_range(
        float(inspection_teams_available), "inspection_teams_available", 0.0, 100_000.0
    )
    rate = require_finite_range(bridges_per_team_per_day, "bridges_per_team_per_day", 0.0, 1_000.0)
    priority = require_finite_range(
        float(priority_routes_bridges), "priority_routes_bridges", 0.0, 1_000_000.0
    )
    daily = teams * rate
    days_all = zone / daily if daily else None
    days_priority = priority / daily if daily else None
    plan_share = planned / zone
    return verdict_result(
        (daily == 0, "no_inspection_teams_for_event"),
        (
            days_priority is not None and days_priority > 3.0,
            "priority_routes_uncleared_after_three_days",
        ),
        (plan_share < 0.5, "most_hazard_bridges_without_plan"),
        (
            days_all is not None and days_all > 30.0,
            "full_network_assessment_over_a_month",
        ),
        ok_state="post_event_readiness_sound",
        plan_coverage_share=round(plan_share, 4),
        days_to_clear_priority=round(days_priority, 2) if days_priority is not None else None,
        days_to_assess_all=round(days_all, 2) if days_all is not None else None,
    )


def exercise_realism(
    *,
    exercises_last_five_years: int,
    live_exercise_share: float,
    scenarios_beyond_design_share: float,
    findings_closed_share: float,
    mutual_aid_agreements: int,
) -> dict[str, Any]:
    """Whether emergency exercises rehearse reality or theatre.

    Tabletop exercises with design scenarios and
    unclosed findings rehearse the meeting, not
    the event. Live share, beyond-design share,
    and findings closure state whether the next
    real event will be the first honest test.
    """
    exercises = require_finite_range(
        float(exercises_last_five_years), "exercises_last_five_years", 0.0, 100_000.0
    )
    live = require_share(live_exercise_share, "live_exercise_share")
    beyond = require_share(scenarios_beyond_design_share, "scenarios_beyond_design_share")
    closed = require_share(findings_closed_share, "findings_closed_share")
    aid = require_finite_range(
        float(mutual_aid_agreements), "mutual_aid_agreements", 0.0, 100_000.0
    )
    return verdict_result(
        (exercises == 0, "no_exercises_event_will_be_first_test"),
        (closed < 0.5, "exercise_findings_unclosed_theatre"),
        (live == 0, "tabletop_only_never_live"),
        (beyond == 0, "scenarios_never_beyond_design"),
        ok_state="exercises_rehearse_reality",
        exercises_last_five_years=int(exercises),
        live_exercise_share=live,
        findings_closed_share=closed,
        mutual_aid_agreements=int(aid),
    )


def seat_width_adequacy(
    *,
    seat_width_mm: float,
    displacement_demand_mm: float,
    skew_degrees: float,
) -> dict[str, Any]:
    """Bearing seat width against seismic displacement.

    Unseating drops spans; seat width must
    swallow displacement plus skew effects.
    Margin states adequacy.
    """
    seat = require_positive(seat_width_mm, "seat_width_mm", max_value=100_000.0)
    demand = require_nonnegative(
        displacement_demand_mm, "displacement_demand_mm", max_value=100_000.0
    )
    skew = require_finite_range(skew_degrees, "skew_degrees", 0.0, 90.0)
    effective_demand = demand * (1.0 + skew / 90.0)
    return verdict_result(
        (seat < effective_demand, "seat_width_insufficient_unseating_risk"),
        (seat < effective_demand * 1.5, "seat_width_margin_thin"),
        ok_state="seat_width_adequate",
        effective_demand_mm=round(effective_demand, 4),
        margin_mm=round(seat - effective_demand, 4),
    )


def restrainer_force(
    *,
    deck_mass_t: float,
    spectral_acceleration_g: float,
    restrainers: int,
) -> dict[str, Any]:
    """Restrainer force demand per cable.

    Longitudinal restrainers share the deck
    inertia force. Force per restrainer states
    the cable size needed.
    """
    mass = require_positive(deck_mass_t, "deck_mass_t", max_value=1e9)
    acceleration = _spectral_input(spectral_acceleration_g)
    count = require_positive(float(restrainers), "restrainers", max_value=100_000.0)
    total_force_kn = mass * acceleration * GRAVITY_M_S2
    return verdict_result(
        (acceleration >= 0.5, "high_seismic_demand_on_restrainers"),
        (count < 2, "single_restrainer_no_redundancy"),
        ok_state="restrainer_demand_ordinary",
        total_force_kn=round(total_force_kn, 4),
        force_per_restrainer_kn=round(total_force_kn / count, 4),
    )


def ductility_capacity_check(
    *,
    displacement_demand_mm: float,
    yield_displacement_mm: float,
    ductility_capacity: float,
) -> dict[str, Any]:
    """Ductility demand against column capacity.

    Columns must bend through demand without
    losing strength. Demand ratio states it.
    """
    demand = require_positive(displacement_demand_mm, "displacement_demand_mm", max_value=100_000.0)
    yield_disp = require_positive(
        yield_displacement_mm, "yield_displacement_mm", max_value=100_000.0
    )
    capacity = require_positive(ductility_capacity, "ductility_capacity", max_value=100.0)
    ratio = demand / yield_disp
    return verdict_result(
        (ratio > capacity, "ductility_demand_exceeds_capacity"),
        (ratio > capacity * 0.8, "ductility_margin_thin"),
        ok_state="ductility_adequate",
        ductility_demand=round(ratio, 4),
        margin=round(capacity - ratio, 4),
    )


def liquefaction_susceptibility(
    *,
    peak_ground_acceleration_g: float,
    groundwater_depth_m: float,
    fines_share: float,
) -> dict[str, Any]:
    """Liquefaction screening from shaking and soil.

    Shallow groundwater and clean sand liquefy.
    Combined index states susceptibility.
    """
    acceleration = require_nonnegative(
        peak_ground_acceleration_g, "peak_ground_acceleration_g", max_value=5.0
    )
    depth = require_positive(groundwater_depth_m, "groundwater_depth_m", max_value=1000.0)
    fines = require_share(fines_share, "fines_share")
    index = acceleration * (1.0 - fines) / max(depth, 0.5)
    return verdict_result(
        (index >= 0.2, "liquefaction_likely"),
        (index >= 0.1, "liquefaction_possible"),
        ok_state="liquefaction_unlikely",
        susceptibility_index=round(index, 6),
    )

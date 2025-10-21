"""Non-destructive testing screens: half-cell, resistivity, cover.

Corrosion of embedded steel announces itself electrically long
before it spalls the cover. A half-cell survey maps the
potential of the reinforcement against a reference electrode;
very negative readings mark where the passive film has broken
down and active corrosion is probable. Concrete resistivity
says how fast that corrosion can run once it starts, because
the corrosion cell needs an ionic path through the pore water.
Cover depth says how long chlorides took to arrive and how
much concrete still protects the bar. Read together, the three
surveys separate steel that is merely at risk from steel that
is actively losing section, which is the difference between
monitoring a deck and programming its repair.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_cover_mm,
    require_finite_range,
    require_positive,
    require_share,
    state_result,
)

# Half-cell potential bands against copper/copper-sulfate, in
# millivolts: above the first, corrosion is unlikely; below
# the second, it is more likely than not underway.
POTENTIAL_UNLIKELY_MV = -200.0
POTENTIAL_PROBABLE_MV = -350.0
# Resistivity bands in kilohm-centimetres: dry, resistive
# concrete starves the corrosion cell; wet, conductive
# concrete lets it run at whatever rate oxygen allows.
RESISTIVITY_SLOW_KOHM_CM = 20.0
RESISTIVITY_FAST_KOHM_CM = 10.0


def half_cell_assessment(
    *,
    potential_mv: float,
    active_area_share: float,
    resistivity_kohm_cm: float,
) -> dict[str, Any]:
    """Screen a half-cell survey point with its resistivity.

    Potential alone overstates danger in dry concrete, where
    steel can sit at a negative potential with no ionic path
    to corrode through, and understates it in wet concrete
    where even a middling potential drives section loss. The
    active area share says whether the reading is a local
    anode worth patching or a deck-wide condition that patch
    repairs will only chase around the slab.
    """
    potential = require_finite_range(potential_mv, "potential_mv", -1_000.0, 500.0)
    active_share = require_share(active_area_share, "active_area_share")
    resistivity = require_positive(resistivity_kohm_cm, "resistivity_kohm_cm", max_value=1_000.0)
    state = first_failure_state(
        (
            potential < POTENTIAL_PROBABLE_MV and resistivity < RESISTIVITY_FAST_KOHM_CM,
            "active_corrosion_fast",
        ),
        (potential < POTENTIAL_PROBABLE_MV and active_share > 0.4, "widespread_active_corrosion"),
        (potential < POTENTIAL_PROBABLE_MV, "active_corrosion_probable"),
        (potential < POTENTIAL_UNLIKELY_MV, "corrosion_uncertain"),
        ok_state="passive_steel_likely",
    )
    return state_result(
        state,
        potential_mv=potential,
        active_area_share=active_share,
        resistivity_kohm_cm=resistivity,
        corrosion_rate_band=(
            "fast"
            if resistivity < RESISTIVITY_FAST_KOHM_CM
            else "slow"
            if resistivity > RESISTIVITY_SLOW_KOHM_CM
            else "moderate"
        ),
    )


def cover_survey_assessment(
    *,
    mean_cover_mm: float,
    minimum_cover_mm: float,
    specified_cover_mm: float,
    chloride_front_mm: float,
) -> dict[str, Any]:
    """Screen cover depth against specification and chloride front.

    Mean cover flatters a deck whose bars wander; the minimum
    is where chlorides arrive first and spalling starts. The
    margin between the chloride front and the shallowest bar
    is the remaining initiation life in millimetres, and a
    front already past the steel means the question has moved
    from prevention to propagation. A deck can pass on mean
    cover while its shallowest bars are already corroding,
    which is why the minimum, not the average, is judged.
    """
    mean_cover = require_cover_mm(mean_cover_mm)
    minimum_cover = require_cover_mm(minimum_cover_mm)
    specified = require_cover_mm(specified_cover_mm)
    front = require_finite_range(chloride_front_mm, "chloride_front_mm", 0.0, 500.0)
    margin = minimum_cover - front
    state = first_failure_state(
        (front >= minimum_cover, "chlorides_reached_steel"),
        (minimum_cover < specified * 0.75, "cover_well_below_specification"),
        (margin < 10.0, "chloride_front_closing"),
        (minimum_cover < specified, "cover_below_specification"),
        ok_state="cover_adequate",
    )
    return state_result(
        state,
        mean_cover_mm=mean_cover,
        minimum_cover_mm=minimum_cover,
        specified_cover_mm=specified,
        chloride_margin_mm=round(margin, 2),
        cover_shortfall_mm=round(max(specified - minimum_cover, 0.0), 2),
    )


def ndt_coverage(
    *,
    elements_total: int,
    elements_tested: int,
    methods_used: int,
    destructive_cores_taken: int,
    readings_per_element_median: float,
) -> dict[str, Any]:
    """Whether non-destructive testing covers enough to conclude.

    NDT conclusions extrapolate from tested elements to
    the structure, and the extrapolation is only as
    honest as the coverage. One method alone carries
    its blind spots into every conclusion — half-cell
    finds corrosion probability, not section loss — so
    method count states corroboration. Cores are the
    ground truth that calibrates the rest; a programme
    with no cores is uncalibrated however many readings
    it took, and readings per element states whether
    each element was characterised or merely touched.
    """
    total = require_finite_range(float(elements_total), "elements_total", 1.0, 1_000_000.0)
    tested = require_finite_range(float(elements_tested), "elements_tested", 0.0, 1_000_000.0)
    methods = require_finite_range(float(methods_used), "methods_used", 0.0, 100.0)
    cores = require_finite_range(
        float(destructive_cores_taken), "destructive_cores_taken", 0.0, 100_000.0
    )
    readings = require_finite_range(
        readings_per_element_median, "readings_per_element_median", 0.0, 1_000_000.0
    )
    coverage = tested / total
    if coverage < 0.3:
        verdict = "ndt_covers_minority_extrapolation_unsafe"
    elif cores == 0:
        verdict = "ndt_uncalibrated_no_cores"
    elif methods < 2:
        verdict = "single_method_blind_spots_uncorroborated"
    elif readings < 5.0:
        verdict = "elements_touched_not_characterised"
    else:
        verdict = "ndt_coverage_sound"
    return state_result(
        verdict,
        tested_coverage_share=round(coverage, 4),
        methods_used=int(methods),
        cores_taken=int(cores),
    )

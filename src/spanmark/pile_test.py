"""Maintained pile load tests and their acceptance.

A pile test proves capacity only if the load was held
long enough for settlement to declare itself: creep at
constant load separates a pile that is carrying from a
pile that is slowly failing. Screening settlement at
working load, creep rate, and residual movement after
unloading names whether the test passed or merely ended.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import first_failure_state, require_finite_range, require_positive

# Settlement at working load beyond this share of pile
# diameter means serviceability, not capacity, governs.
SETTLEMENT_RATIO_LIMIT = 0.01
# Creep rate ceiling at test load, millimetres per log
# cycle of time, before the pile is judged plunging.
CREEP_RATE_LIMIT_MM = 2.0


def creep_rate_mm(
    *, settlement_start_mm: float, settlement_end_mm: float, time_ratio: float
) -> float:
    """Settlement per tenfold increase in hold time.

    Plotting settlement against log time straightens creep
    into a slope; the slope, not the total, says whether
    the pile stabilises or keeps travelling.
    """
    start = require_finite_range(settlement_start_mm, "settlement_start_mm", 0.0, 1_000.0)
    end = require_finite_range(settlement_end_mm, "settlement_end_mm", 0.0, 1_000.0)
    ratio = require_positive(time_ratio, "time_ratio", max_value=1_000.0)
    return round((end - start) / math.log10(ratio), 4) if ratio != 1.0 else 0.0


def elastic_shortening_mm(
    *, load_kn: float, length_m: float, area_mm2: float, modulus_gpa: float
) -> float:
    """Shaft shortening the head settlement must first explain.

    Head movement smaller than elastic shortening means
    load never reached the toe; larger means the soil
    around shaft and toe is doing the moving.
    """
    load = require_positive(load_kn, "load_kn", max_value=200_000.0)
    length = require_positive(length_m, "length_m", max_value=200.0)
    area = require_positive(area_mm2, "area_mm2", max_value=10_000_000.0)
    modulus = require_positive(modulus_gpa, "modulus_gpa", max_value=300.0)
    return round(load * 1_000.0 * length * 1_000.0 / (area * modulus * 1_000.0), 4)


def pile_test_assessment(
    *,
    diameter_mm: float,
    working_load_kn: float,
    test_load_kn: float,
    settlement_at_working_mm: float,
    settlement_at_test_mm: float,
    creep_start_mm: float,
    creep_end_mm: float,
    creep_time_ratio: float,
    residual_settlement_mm: float,
    length_m: float,
    area_mm2: float,
    modulus_gpa: float,
) -> dict[str, Any]:
    """Screen one maintained load test for acceptance."""
    diameter = require_positive(diameter_mm, "diameter_mm", max_value=5_000.0)
    working = require_positive(working_load_kn, "working_load_kn", max_value=200_000.0)
    test = require_positive(test_load_kn, "test_load_kn", max_value=400_000.0)
    at_working = require_finite_range(
        settlement_at_working_mm, "settlement_at_working_mm", 0.0, 1_000.0
    )
    at_test = require_finite_range(settlement_at_test_mm, "settlement_at_test_mm", 0.0, 1_000.0)
    residual = require_finite_range(residual_settlement_mm, "residual_settlement_mm", 0.0, 1_000.0)
    creep = creep_rate_mm(
        settlement_start_mm=creep_start_mm,
        settlement_end_mm=creep_end_mm,
        time_ratio=creep_time_ratio,
    )
    shortening = elastic_shortening_mm(
        load_kn=test, length_m=length_m, area_mm2=area_mm2, modulus_gpa=modulus_gpa
    )
    state = first_failure_state(
        (test < 1.5 * working, "test_load_insufficient"),
        (at_working / diameter > SETTLEMENT_RATIO_LIMIT, "working_settlement_high"),
        (creep > CREEP_RATE_LIMIT_MM, "creep_rate_high"),
        (residual > 0.5 * at_test, "residual_settlement_high"),
        ok_state="acceptable",
    )
    return {
        "proof_ratio": round(test / working, 3),
        "creep_rate_mm_per_cycle": creep,
        "elastic_shortening_mm": shortening,
        "soil_movement_mm": round(at_test - shortening, 4),
        "state": state,
    }


def integrity_assessment(
    *,
    pile_length_m: float,
    reflection_depth_m: float,
    wave_speed_m_s: float,
    expected_wave_speed_m_s: float,
    impedance_change_share: float,
) -> dict[str, Any]:
    """Screen low-strain integrity reflections in piles.

    A reflection above the toe means necking, a crack,
    or soil inclusion; its depth comes from wave travel
    time, and a slow wave means concrete weaker than
    the mix design promised.
    """
    length = require_positive(pile_length_m, "pile_length_m", max_value=200.0)
    depth = require_finite_range(reflection_depth_m, "reflection_depth_m", 0.0, 200.0)
    speed = require_positive(wave_speed_m_s, "wave_speed_m_s", max_value=10_000.0)
    expected = require_positive(
        expected_wave_speed_m_s, "expected_wave_speed_m_s", max_value=10_000.0
    )
    change = require_finite_range(impedance_change_share, "impedance_change_share", -1.0, 1.0)
    state = first_failure_state(
        (depth > length, "reflection_beyond_toe"),
        (speed < 0.85 * expected, "wave_speed_low"),
        (change < -0.3 and depth < length, "section_loss_suspected"),
        (change > 0.5, "bulge_suspected"),
        ok_state="acceptable",
    )
    return {"depth_share": round(depth / length, 4), "state": state}

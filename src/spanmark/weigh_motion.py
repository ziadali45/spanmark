"""Weigh-in-motion sensors in the deck pavement.

Pavement sensors weigh axles at highway speed and feed
both enforcement screening and the load spectra fatigue
design depends on, but temperature, speed, and pavement
stiffness all bend the reading. Screening calibration
error, drift, and capture rate names whether the data is
evidence or decoration.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import (
    first_failure_state,
    require_finite_range,
    require_nonnegative,
    require_positive,
    require_share,
    state_result,
)

# Gross weight error beyond this share fails enforcement
# screening use, whatever the capture rate.
ERROR_LIMIT_SHARE = 0.1


def calibration_error_share(*, measured_kn: float, reference_kn: float) -> float:
    """Signed error against a statically weighed reference truck.

    Calibration runs use known axle loads at several
    speeds; a single-speed calibration hides the speed
    dependence that dominates real traffic error.
    """
    measured = require_positive(measured_kn, "measured_kn", max_value=2_000.0)
    reference = require_positive(reference_kn, "reference_kn", max_value=2_000.0)
    return round((measured - reference) / reference, 4)


def weigh_motion_assessment(
    *,
    measured_kn: float,
    reference_kn: float,
    drift_share: float,
    capture_share: float,
    speed_kmh: float,
    speed_limit_kmh: float,
) -> dict[str, Any]:
    """Screen one WIM site calibration and capture health."""
    drift = require_finite_range(drift_share, "drift_share", -1.0, 1.0)
    capture = require_share(capture_share, "capture_share")
    speed = require_positive(speed_kmh, "speed_kmh", max_value=200.0)
    limit = require_positive(speed_limit_kmh, "speed_limit_kmh", max_value=200.0)
    error = calibration_error_share(measured_kn=measured_kn, reference_kn=reference_kn)
    state = first_failure_state(
        (abs(error) > ERROR_LIMIT_SHARE, "calibration_error_high"),
        (abs(drift) > ERROR_LIMIT_SHARE, "drift_high"),
        (capture < 0.95, "capture_rate_low"),
        (speed > limit, "speed_beyond_calibration"),
    )
    return state_result(
        state,
        error_share=error,
        drift_share=drift,
        capture_share=capture,
    )


def axle_damage_spectrum(
    *,
    mean_axle_load_kn: float,
    reference_axle_kn: float,
    trucks_per_day: float,
    overloaded_share: float,
    overload_factor: float,
    design_trucks_per_day: float,
) -> dict[str, Any]:
    """Equivalent standard axles from the measured load spectrum.

    Pavement and deck fatigue obey a fourth-power law, so
    a small share of overloaded axles does most of the
    damage. The spectrum states equivalent standard axles
    per day against the design assumption, with the
    overloaded share's contribution named separately —
    enforcement is a fatigue intervention.
    """
    mean_load = require_positive(mean_axle_load_kn, "mean_axle_load_kn", max_value=2_000.0)
    reference = require_positive(reference_axle_kn, "reference_axle_kn", max_value=2_000.0)
    trucks = require_nonnegative(trucks_per_day, "trucks_per_day", max_value=1_000_000.0)
    overloaded = require_share(overloaded_share, "overloaded_share")
    factor = require_finite_range(overload_factor, "overload_factor", 1.0, 5.0)
    design = require_positive(design_trucks_per_day, "design_trucks_per_day", max_value=1e9)
    legal_damage = (mean_load / reference) ** 4
    overload_damage = legal_damage * factor**4
    mean_damage = (1.0 - overloaded) * legal_damage + overloaded * overload_damage
    equivalent_per_day = trucks * mean_damage
    overload_contribution = overloaded * overload_damage / mean_damage if mean_damage else 0.0
    state = first_failure_state(
        (equivalent_per_day > design, "measured_spectrum_beyond_design"),
        (overload_contribution >= 0.5, "overloads_do_most_of_the_damage"),
        (equivalent_per_day > 0.85 * design, "spectrum_approaching_design"),
        ok_state="load_spectrum_within_design",
    )
    return state_result(
        state,
        equivalent_standard_axles_per_day=round(equivalent_per_day, 2),
        mean_damage_per_truck=round(mean_damage, 4),
        overload_damage_share=round(overload_contribution, 4),
        spectrum_to_design_ratio=round(equivalent_per_day / design, 4),
    )

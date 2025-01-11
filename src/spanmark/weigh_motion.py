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

from spanmark.validation import first_failure_state, require_finite_range, require_positive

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
    capture = require_finite_range(capture_share, "capture_share", 0.0, 1.0)
    speed = require_positive(speed_kmh, "speed_kmh", max_value=200.0)
    limit = require_positive(speed_limit_kmh, "speed_limit_kmh", max_value=200.0)
    error = calibration_error_share(measured_kn=measured_kn, reference_kn=reference_kn)
    state = first_failure_state(
        (abs(error) > ERROR_LIMIT_SHARE, "calibration_error_high"),
        (abs(drift) > ERROR_LIMIT_SHARE, "drift_high"),
        (capture < 0.95, "capture_rate_low"),
        (speed > limit, "speed_beyond_calibration"),
        ok_state="acceptable",
    )
    return {
        "error_share": error,
        "drift_share": drift,
        "capture_share": capture,
        "state": state,
    }

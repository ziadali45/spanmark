"""Modal testing: natural frequencies and damping.

Measured frequencies reveal stiffness and boundary
conditions. Frequency shift and damping state
structural change.
"""

from __future__ import annotations

import math
from typing import Any

from spanmark.validation import require_positive_fields


def frequency_shift(
    *,
    baseline_frequency_hz: float,
    current_frequency_hz: float,
    temperature_correction_share: float = 0.0,
) -> dict[str, Any]:
    """Natural frequency change after temperature correction.

    Frequency drops signal stiffness loss; temperature
    effects must be removed before damage is claimed.
    """
    require_positive_fields(
        baseline_frequency_hz=baseline_frequency_hz,
        current_frequency_hz=current_frequency_hz,
    )
    corrected = current_frequency_hz * (1.0 + temperature_correction_share)
    shift_share = corrected / baseline_frequency_hz - 1.0
    stiffness_change = (corrected / baseline_frequency_hz) ** 2 - 1.0
    if shift_share < -0.05:
        state = "frequency_drop_investigate_damage"
    elif shift_share < -0.02:
        state = "frequency_drop_monitor"
    else:
        state = "frequency_stable"
    return {
        "state": state,
        "frequency_shift_share": round(shift_share, 4),
        "stiffness_change_share": round(stiffness_change, 4),
    }


def damping_estimate(
    *,
    peak_amplitudes: list[float],
) -> dict[str, Any]:
    """Damping ratio from logarithmic decrement of peaks.

    Successive peak decay states energy dissipation;
    low damping means vibration serviceability risk.
    """
    from spanmark.errors import ValidationError

    if len(peak_amplitudes) < 2:
        raise ValidationError("at least two peaks are required")
    if any(peak <= 0.0 for peak in peak_amplitudes):
        raise ValidationError("peaks must be positive")
    decrement = math.log(peak_amplitudes[0] / peak_amplitudes[-1]) / (len(peak_amplitudes) - 1)
    damping_ratio = decrement / math.sqrt(4.0 * math.pi**2 + decrement**2)
    if damping_ratio < 0.005:
        state = "damping_very_low_vibration_risk"
    elif damping_ratio < 0.02:
        state = "damping_typical"
    else:
        state = "damping_high"
    return {
        "state": state,
        "damping_ratio": round(damping_ratio, 6),
        "logarithmic_decrement": round(decrement, 4),
    }

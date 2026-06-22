"""Structural health monitoring: alarms and thresholds.

Monitoring systems drown engineers in false alarms
or miss real damage. Threshold setting and alarm
rates state system usefulness.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def alarm_threshold(
    *,
    baseline_mean: float,
    baseline_standard_deviation: float,
    sigma_multiplier: float = 3.0,
) -> dict[str, Any]:
    """Alarm threshold from baseline statistics.

    Three sigma balances false alarms against missed
    damage; threshold states detection sensitivity.
    """
    require_nonnegative_fields(baseline_standard_deviation=baseline_standard_deviation)
    require_positive_fields(sigma_multiplier=sigma_multiplier)
    threshold = baseline_mean + sigma_multiplier * baseline_standard_deviation
    false_alarm_share = 0.00135 if sigma_multiplier >= 3.0 else 0.0228
    return {
        "state": "threshold_set",
        "alarm_threshold": round(threshold, 4),
        "false_alarm_share": false_alarm_share,
    }


def alarm_burden(
    *,
    alarms_per_month: float,
    genuine_share: float,
    investigation_hours_each: float = 4.0,
) -> dict[str, Any]:
    """Engineer burden from monitoring alarms.

    Mostly-false alarm streams get ignored; genuine
    share and investigation time state whether the
    system helps or harms.
    """
    require_nonnegative_fields(alarms_per_month=alarms_per_month)
    require_positive_fields(investigation_hours_each=investigation_hours_each)
    if not 0.0 <= genuine_share <= 1.0:
        from spanmark.errors import ValidationError

        raise ValidationError("genuine share must be in [0, 1]")
    monthly_hours = alarms_per_month * investigation_hours_each
    genuine_alarms = alarms_per_month * genuine_share
    if genuine_share < 0.05 and alarms_per_month > 10.0:
        state = "alarm_fatigue_retune_thresholds"
    elif monthly_hours > 40.0:
        state = "alarm_burden_high"
    else:
        state = "alarm_burden_manageable"
    return {
        "state": state,
        "monthly_investigation_hours": round(monthly_hours, 4),
        "genuine_alarms_per_month": round(genuine_alarms, 4),
    }

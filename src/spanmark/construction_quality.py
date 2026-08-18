"""Construction quality: inspection test plans and NCRs.

Quality failures in concrete and steelwork surface
decades later. Test pass rates and nonconformance
closure state build quality.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_nonnegative_fields, require_positive_fields


def concrete_strength_compliance(
    *,
    results_mpa: list[float],
    specified_strength_mpa: float,
) -> dict[str, Any]:
    """Concrete cube results against specified strength.

    Mean and minimum criteria both govern acceptance;
    a single low result can reject a pour.
    """
    if not results_mpa:
        raise ValidationError("at least one result is required")
    require_positive_fields(specified_strength_mpa=specified_strength_mpa)
    mean_strength = sum(results_mpa) / len(results_mpa)
    minimum = min(results_mpa)
    mean_ok = mean_strength >= specified_strength_mpa + 4.0
    minimum_ok = minimum >= specified_strength_mpa - 4.0
    if mean_ok and minimum_ok:
        state = "concrete_accepted"
    elif not minimum_ok:
        state = "concrete_minimum_failure_investigate"
    else:
        state = "concrete_mean_shortfall"
    return {
        "state": state,
        "mean_strength_mpa": round(mean_strength, 4),
        "minimum_strength_mpa": minimum,
        "result_count": len(results_mpa),
    }


def ncr_closure(
    *,
    ncrs_raised: int,
    ncrs_closed: int,
    oldest_open_days: float = 0.0,
) -> dict[str, Any]:
    """Nonconformance report closure performance.

    Ageing open NCRs signal quality system drift;
    closure rate and oldest age state control.
    """
    require_nonnegative_fields(
        ncrs_raised=float(ncrs_raised),
        ncrs_closed=float(ncrs_closed),
        oldest_open_days=oldest_open_days,
    )
    if ncrs_closed > ncrs_raised:
        raise ValidationError("closed NCRs cannot exceed raised")
    closure_rate = ncrs_closed / ncrs_raised if ncrs_raised else 1.0
    if oldest_open_days > 90.0:
        state = "ncr_ageing_escalate"
    elif closure_rate < 0.8:
        state = "ncr_closure_slow"
    else:
        state = "ncr_control_adequate"
    return {
        "state": state,
        "closure_rate": round(closure_rate, 4),
        "ncrs_open": ncrs_raised - ncrs_closed,
    }

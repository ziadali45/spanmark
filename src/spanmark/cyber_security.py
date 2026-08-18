"""Cyber security: operational technology on smart bridges.

Connected sensors and control systems invite
attack. Exposure, patching, and segmentation state
security posture.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def exposure_score(
    *,
    internet_facing_systems: int,
    total_systems: int,
    unpatched_critical: int = 0,
    segmented_share: float = 0.0,
) -> dict[str, Any]:
    """Cyber exposure score for bridge control systems.

    Internet-facing unpatched systems dominate risk;
    segmentation contains breaches.
    """
    require_positive_fields(total_systems=float(total_systems))
    require_nonnegative_fields(
        internet_facing_systems=float(internet_facing_systems),
        unpatched_critical=float(unpatched_critical),
    )
    if not 0.0 <= segmented_share <= 1.0:
        from spanmark.errors import ValidationError

        raise ValidationError("segmented share must be in [0, 1]")
    exposure = internet_facing_systems / total_systems
    score = exposure * 0.5 + min(unpatched_critical / 10.0, 1.0) * 0.3
    score += (1.0 - segmented_share) * 0.2
    if score > 0.6:
        state = "cyber_exposure_high_remediate"
    elif score > 0.35:
        state = "cyber_exposure_moderate"
    else:
        state = "cyber_exposure_managed"
    return {
        "state": state,
        "exposure_score": round(score, 4),
    }


def patch_compliance(
    *,
    systems_patched_within_sla: int,
    total_systems: int,
    mean_days_to_patch: float,
) -> dict[str, Any]:
    """Patch compliance against service level.

    Slow patching leaves known vulnerabilities open
    on operational systems.
    """
    require_positive_fields(total_systems=float(total_systems))
    require_nonnegative_fields(
        systems_patched_within_sla=float(systems_patched_within_sla),
        mean_days_to_patch=mean_days_to_patch,
    )
    compliance = systems_patched_within_sla / total_systems
    if compliance >= 0.95 and mean_days_to_patch <= 14.0:
        state = "patching_healthy"
    elif compliance >= 0.8:
        state = "patching_lagging"
    else:
        state = "patching_failing_escalate"
    return {
        "state": state,
        "compliance_share": round(compliance, 4),
    }

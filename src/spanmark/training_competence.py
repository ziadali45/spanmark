"""Training and competence: certification and currency.

Inspectors need certified competence kept current.
Certification coverage and expiry states audit
readiness.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_nonnegative_fields, require_positive_fields


def certification_coverage(
    *,
    total_staff: int,
    certified_staff: int,
    required_share: float = 0.9,
) -> dict[str, Any]:
    """Certified share of inspection workforce.

    Coverage against requirement states whether
    inspections can be signed off compliantly.
    """
    require_positive_fields(total_staff=float(total_staff))
    require_nonnegative_fields(certified_staff=float(certified_staff))
    if certified_staff > total_staff:
        raise ValidationError("certified cannot exceed total")
    coverage = certified_staff / total_staff
    shortfall = max(int(total_staff * required_share) - certified_staff, 0)
    if coverage >= required_share:
        state = "certification_coverage_adequate"
    elif coverage > 0.7:
        state = "certification_gap_training_plan"
    else:
        state = "certification_gap_critical"
    return {
        "state": state,
        "coverage_share": round(coverage, 4),
        "staff_shortfall": shortfall,
    }


def expiry_profile(
    *,
    certifications_expiring_12_months: int,
    total_certifications: int,
    renewal_capacity_per_month: float,
) -> dict[str, Any]:
    """Certification renewal workload against capacity.

    Expiry bulge against assessor capacity states
    lapse risk.
    """
    require_positive_fields(
        total_certifications=float(total_certifications),
        renewal_capacity_per_month=renewal_capacity_per_month,
    )
    require_nonnegative_fields(
        certifications_expiring_12_months=float(certifications_expiring_12_months),
    )
    monthly_demand = certifications_expiring_12_months / 12.0
    utilisation = monthly_demand / renewal_capacity_per_month
    if utilisation > 1.0:
        state = "renewal_capacity_exceeded_lapses_expected"
    elif utilisation > 0.8:
        state = "renewal_capacity_tight"
    else:
        state = "renewal_capacity_adequate"
    return {
        "state": state,
        "monthly_renewal_demand": round(monthly_demand, 4),
        "capacity_utilisation": round(utilisation, 4),
    }

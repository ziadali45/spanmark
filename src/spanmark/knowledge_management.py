"""Knowledge management: expertise capture and succession.

Bridge expertise retires with engineers. Key-person
dependency and documentation state succession risk.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import require_nonnegative_fields, require_positive_fields


def key_person_risk(
    *,
    critical_processes: int,
    processes_with_single_expert: int,
    experts_retiring_5_years: int,
) -> dict[str, Any]:
    """Key-person dependency across critical processes.

    Single-expert processes with retiring experts
    state urgent knowledge capture need.
    """
    require_positive_fields(critical_processes=float(critical_processes))
    require_nonnegative_fields(
        processes_with_single_expert=float(processes_with_single_expert),
        experts_retiring_5_years=float(experts_retiring_5_years),
    )
    single_share = processes_with_single_expert / critical_processes
    if single_share > 0.4 and experts_retiring_5_years > 0:
        state = "key_person_risk_critical_capture_now"
    elif single_share > 0.25:
        state = "key_person_risk_material"
    else:
        state = "knowledge_resilience_adequate"
    return {
        "state": state,
        "single_expert_share": round(single_share, 4),
    }


def documentation_currency(
    *,
    documents_total: int,
    documents_reviewed_on_time: int,
    average_document_age_years: float,
) -> dict[str, Any]:
    """Technical documentation currency.

    Stale guidance misleads maintenance; review
    compliance and age state trust.
    """
    require_positive_fields(documents_total=float(documents_total))
    require_nonnegative_fields(
        documents_reviewed_on_time=float(documents_reviewed_on_time),
        average_document_age_years=average_document_age_years,
    )
    compliance = documents_reviewed_on_time / documents_total
    if compliance >= 0.9 and average_document_age_years <= 5.0:
        state = "documentation_current"
    elif compliance >= 0.7:
        state = "documentation_lagging"
    else:
        state = "documentation_stale_review_programme"
    return {
        "state": state,
        "review_compliance_share": round(compliance, 4),
    }

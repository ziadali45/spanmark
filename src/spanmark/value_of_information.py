"""Value of information: when inspection pays for itself.

Detailed inspection costs money and closures.
Expected value of sample information states
whether better knowledge changes the decision
enough to justify its price.
"""

from __future__ import annotations

from typing import Any

from spanmark.errors import ValidationError
from spanmark.validation import require_nonnegative_fields, require_positive_fields


def inspection_value(
    *,
    defect_probability: float,
    repair_cost_now: float,
    failure_cost: float,
    inspection_cost: float,
    detection_probability: float = 0.9,
) -> dict[str, Any]:
    """Expected saving from inspecting before deciding repair.

    Without inspection the cheaper of repair now and
    expected failure governs; with inspection repair
    follows detection. The difference, net of
    inspection cost, states whether to look.
    """
    if not 0.0 <= defect_probability <= 1.0:
        raise ValidationError("defect probability must be in [0, 1]")
    if not 0.0 < detection_probability <= 1.0:
        raise ValidationError("detection probability must be in (0, 1]")
    require_positive_fields(repair_cost_now=repair_cost_now, failure_cost=failure_cost)
    require_nonnegative_fields(inspection_cost=inspection_cost)
    uninformed_cost = min(repair_cost_now, defect_probability * failure_cost)
    informed_cost = inspection_cost + (
        defect_probability * detection_probability * repair_cost_now
        + defect_probability * (1.0 - detection_probability) * failure_cost
    )
    net_value = uninformed_cost - informed_cost
    state = "inspection_pays_for_itself" if net_value > 0.0 else "inspection_not_worth_cost"
    return {
        "state": state,
        "uninformed_expected_cost": round(uninformed_cost, 4),
        "informed_expected_cost": round(informed_cost, 4),
        "net_value_of_inspection": round(net_value, 4),
    }

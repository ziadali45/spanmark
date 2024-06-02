"""Shared shape of bridge component registers.

Barriers, bearings, coatings, drainage assets, and expansion joints
are different assets with different fields, but as registers they
share one invariant: each entry belongs to a bridge, carries a code
unique on that bridge, is condition-graded on the 0-9 scale, and
starts life in service. That core is built here once so a change to
the grading scale or the starting status cannot land in one
register and miss the others; each module supplies only its own
validated fields.
"""

from __future__ import annotations

from typing import Any

from spanmark.validation import parse_date, require_code, require_int_range, require_text


def component_values(bridge_id: int, code: str, condition: int, **fields: Any) -> dict[str, Any]:
    """Validated core values for one component register entry.

    ``fields`` are the register's own already-validated columns.
    The core keys are written after them so a register field can
    never shadow the bridge, code, condition, or starting status.
    """
    values = dict(fields)
    values.update(
        {
            "bridge_id": bridge_id,
            "code": require_code(code),
            "condition": require_int_range(condition, "condition", 0, 9),
            "status": "in_service",
        }
    )
    return values


def reading_values(
    parent_key: str,
    parent_id: int,
    measured_on: str,
    measured_by: str,
    **fields: Any,
) -> dict[str, Any]:
    """Validated core values for one component reading.

    Every reading names its parent asset, the day it was measured,
    and who measured it; the measured quantities themselves are the
    register's own validated fields. Attribution is required text,
    never blank, so a reading always has an accountable source.
    """
    values = dict(fields)
    values.update(
        {
            parent_key: parent_id,
            "measured_on": parse_date(measured_on, "measured_on").isoformat(),
            "measured_by": require_text(measured_by, "measured_by", max_length=120),
        }
    )
    return values

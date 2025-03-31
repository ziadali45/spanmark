"""Navigation marks: pier lights, channel lights, and dayboards.

A bridge over navigable water must announce itself at night
and in fog. Each mark carries its required visible range,
lamp draw, and battery; readings record the range actually
observed, voltage under load, and hours dark. A mark below
its required range is a hazard, not a backlog item.
"""

from __future__ import annotations

from typing import Any

from spanmark import planning, registers
from spanmark.store import Store
from spanmark.validation import (
    first_failure_state,
    require_cents,
    require_choice,
    require_finite_range,
    require_int_range,
    require_positive,
)

MARK_TYPES = ("channel_light", "pier_light", "dayboard", "racon", "fog_signal", "leading_light")
_SPEC = registers.RegisterSpec("navmark_units", "navmark_readings", "navigation mark")
BATTERY_LOW_V = 11.8
OUTAGE_ALERT_HOURS = 24.0
RANGE_MARGIN_SHARE = 1.10


def register_mark(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    code: str,
    location: str,
    mark_type: str,
    required_range_nm: float,
    lamp_watts: float,
    battery_capacity_ah: float,
    design_life_years: int,
    renewal_cost_cents: int,
    installed_on: str,
    condition: int,
) -> dict[str, Any]:
    values = registers.component_values(
        bridge_id,
        code,
        condition,
        location,
        installed_on,
        mark_type=require_choice(mark_type, "mark_type", MARK_TYPES),
        required_range_nm=require_positive(required_range_nm, "required_range_nm", max_value=50.0),
        lamp_watts=require_finite_range(lamp_watts, "lamp_watts", 0.0, 10_000.0),
        battery_capacity_ah=require_finite_range(
            battery_capacity_ah, "battery_capacity_ah", 0.0, 100_000.0
        ),
        design_life_years=require_int_range(design_life_years, "design_life_years", 1, 60),
        renewal_cost_cents=require_cents(renewal_cost_cents, "renewal_cost_cents"),
    )
    return registers.create_component(store, _SPEC, values, actor)


def record_observation(
    store: Store,
    *,
    actor: str,
    unit_id: int,
    measured_on: str,
    visible_range_nm: float,
    battery_voltage_v: float,
    lamp_current_a: float,
    outage_hours: float,
    measured_by: str,
) -> dict[str, Any]:
    visible = require_finite_range(visible_range_nm, "visible_range_nm", 0.0, 50.0)
    values = registers.reading_values(
        "unit_id",
        unit_id,
        measured_on,
        measured_by,
        visible_range_nm=visible,
        battery_voltage_v=require_finite_range(battery_voltage_v, "battery_voltage_v", 0.0, 100.0),
        lamp_current_a=require_finite_range(lamp_current_a, "lamp_current_a", 0.0, 1_000.0),
        outage_hours=require_finite_range(outage_hours, "outage_hours", 0.0, 100_000.0),
    )
    detail = f"navigation mark {unit_id} seen at {visible:g} nm"
    return registers.record_reading(store, _SPEC, unit_id, values, actor, detail)


def list_marks(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return store.rows_on_bridge("navmark_units", bridge_id)


def transition_mark(store: Store, *, actor: str, unit_id: int, status: str) -> dict[str, Any]:
    """Retire a mark as replaced or removed; no return."""
    return registers.transition_register(store, _SPEC, unit_id, actor, status)


_LATEST_SQL = registers.latest_reading_sql(
    _SPEC,
    "unit_id",
    ("visible_range_nm", "battery_voltage_v", "lamp_current_a", "outage_hours"),
)


def _assess(row: dict[str, Any], as_of: str) -> dict[str, Any]:
    age_years = registers.age_years_on(row, as_of, "installed_on")
    design_life = int(row["design_life_years"])
    required = float(row["required_range_nm"])
    watts = float(row["lamp_watts"])
    visible = row["visible_range_nm"]
    voltage = float(row["battery_voltage_v"]) if visible is not None else None
    current = float(row["lamp_current_a"]) if visible is not None else None
    outage = float(row["outage_hours"]) if visible is not None else None
    seen = float(visible) if visible is not None else None
    autonomy = None
    if voltage is not None and watts > 0:
        autonomy = round(float(row["battery_capacity_ah"]) * voltage / watts, 1)
    state = first_failure_state(
        (visible is None, "no_reading"),
        (current is not None and watts > 0 and current == 0, "lamp_dark"),
        (seen is not None and seen < required, "range_short"),
        (voltage is not None and watts > 0 and voltage < BATTERY_LOW_V, "battery_low"),
        (outage is not None and outage > OUTAGE_ALERT_HOURS, "outage_excessive"),
        (seen is not None and seen < RANGE_MARGIN_SHARE * required, "range_margin_low"),
        (age_years > design_life, "end_of_life"),
        ok_state="sound",
    )
    return registers.assessed_result(
        row,
        "unit_id",
        "mark_type",
        age_years,
        design_life,
        state,
        {
            "required_range_nm": required,
            "visible_range_nm": seen,
            "range_margin_nm": round(seen - required, 3) if seen is not None else None,
            "battery_voltage_v": voltage,
            "lamp_current_a": current,
            "outage_hours": outage,
            "battery_autonomy_hours": autonomy,
        },
    )


def mark_assessment(store: Store, unit_id: int, *, as_of: str) -> dict[str, Any]:
    return registers.assessment_on(store, _SPEC, _LATEST_SQL, _assess, unit_id, as_of)


def navmark_attention(store: Store, *, as_of: str) -> dict[str, Any]:
    """Marks dark, short of range, or low on battery, least margin first."""
    return registers.dated_attention(
        store,
        _LATEST_SQL,
        _assess,
        as_of,
        checked_key="marks_checked",
        healthy_states=("sound", "no_reading"),
        margin_key="range_margin_nm",
        id_key="unit_id",
    )


def renewal_programme(store: Store, *, as_of: str, horizon_years: int = 10) -> dict[str, Any]:
    """Marks to renew within the horizon, costed by year."""
    return planning.renewal_programme_for(
        store,
        _LATEST_SQL,
        as_of=as_of,
        horizon_years=horizon_years,
        assess=_assess,
        failed_states=("lamp_dark", "range_short", "battery_low"),
        due_key="renewal_due_on",
        cents_key="renewal_cents",
        cost_field="renewal_cost_cents",
        id_key="unit_id",
        summary_key="marks_due",
    )

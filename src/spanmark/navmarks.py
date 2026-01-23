"""Navigation marks: pier lights, channel lights, and dayboards.

A bridge over navigable water must announce itself at night
and in fog. Each mark carries its required visible range,
lamp draw, and battery; readings record the range actually
observed, voltage under load, and hours dark. A mark below
its required range is a hazard, not a backlog item.
"""

from __future__ import annotations

from typing import Any

from spanmark import registers
from spanmark.store import Store
from spanmark.validation import verdict_result

MARK_TYPES = ("channel_light", "pier_light", "dayboard", "racon", "fog_signal", "leading_light")
_SPEC = registers.RegisterSpec("navmark_units", "navmark_readings", "navigation mark")
BATTERY_LOW_V = 11.8
OUTAGE_ALERT_HOURS = 24.0
RANGE_MARGIN_SHARE = 1.10


register_mark = registers.component_register(
    _SPEC,
    (
        ("mark_type", registers.choice_field(MARK_TYPES)),
        ("required_range_nm", registers.positive_field(50.0)),
        ("lamp_watts", registers.finite_field(0.0, 10_000.0)),
        ("battery_capacity_ah", registers.finite_field(0.0, 100_000.0)),
        registers.DESIGN_LIFE_FIELD,
        registers.RENEWAL_COST_FIELD,
    ),
)

record_observation = registers.reading_recorder(
    _SPEC,
    "unit_id",
    (
        ("visible_range_nm", registers.finite_field(0.0, 50.0)),
        ("battery_voltage_v", registers.finite_field(0.0, 100.0)),
        ("lamp_current_a", registers.finite_field(0.0, 1_000.0)),
        ("outage_hours", registers.finite_field(0.0, 100_000.0)),
    ),
    lambda uid, values: f"navigation mark {uid} seen at {values['visible_range_nm']:g} nm",
)


list_marks, transition_mark = registers.list_and_transition(_SPEC, "unit_id")


_READING_COLUMNS = ("visible_range_nm", "battery_voltage_v", "lamp_current_a", "outage_hours")
_LATEST_SQL = registers.latest_reading_sql(_SPEC, "unit_id", _READING_COLUMNS)
_BRIDGE_SQL = registers.bridge_latest_reading_sql(_SPEC, "unit_id", _READING_COLUMNS)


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
    return registers.assessed_result(
        row,
        "unit_id",
        "mark_type",
        age_years,
        design_life,
        verdict_result(
            (visible is None, "no_reading"),
            (current is not None and watts > 0 and current == 0, "lamp_dark"),
            (seen is not None and seen < required, "range_short"),
            (voltage is not None and watts > 0 and voltage < BATTERY_LOW_V, "battery_low"),
            (outage is not None and outage > OUTAGE_ALERT_HOURS, "outage_excessive"),
            (seen is not None and seen < RANGE_MARGIN_SHARE * required, "range_margin_low"),
            (age_years > design_life, "end_of_life"),
            ok_state="sound",
        )["state"],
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


mark_assessment, navmark_attention, renewal_programme = registers.dated_views(
    _SPEC,
    _LATEST_SQL,
    _assess,
    id_key="unit_id",
    checked_key="marks_checked",
    healthy_states=("sound", "no_reading"),
    margin_key="range_margin_nm",
    failed_states=("lamp_dark", "range_short", "battery_low"),
    summary_key="marks_due",
)


def assessed_marks_on_bridge(store: Store, bridge_id: int, *, as_of: str) -> list[dict[str, Any]]:
    """Every in-service mark on one bridge, assessed in one query."""
    return registers.assessed_on_bridge(store, _BRIDGE_SQL, _assess, bridge_id, as_of)


def assessed_marks_by_bridge(store: Store, *, as_of: str) -> dict[int, list[dict[str, Any]]]:
    """Every in-service mark assessed, grouped by bridge, one query."""
    return registers.assessed_by_bridge(store, _LATEST_SQL, _assess, as_of)

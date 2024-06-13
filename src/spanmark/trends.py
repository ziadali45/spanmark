"""Reading trends: where a component measurement is heading.

A single reading says where a component is; the series says where
it is going. Each register's readings are fitted with an ordinary
least-squares line over time, and the fit is projected to the
register's alert threshold so planning sees a crossing date, not
just a current value. The fit is reported with its residual
spread, and a series too short or too noisy to trust says so
instead of projecting false precision.
"""

from __future__ import annotations

import math
from datetime import date

from spanmark import joints
from spanmark.errors import ValidationError
from spanmark.store import Store
from spanmark.validation import parse_date

# Reading series per register: parent table, readings table, the
# foreign key, the measured column, and the alert threshold the
# projection aims at. Joint gaps are corrected to the reference
# temperature by the caller series below, not fitted raw.
_SERIES: dict[str, tuple[str, str, str, str, float]] = {
    "bearing": ("bearings", "bearing_readings", "bearing_id", "offset_mm", 25.0),
    "coating": ("coatings", "coating_readings", "coating_id", "breakdown_pct", 5.0),
    "drainage": ("drainage_assets", "drainage_readings", "drainage_id", "blockage_pct", 40.0),
    "cable": ("stay_cables", "cable_readings", "cable_id", "tension_kn", 0.0),
}
REGISTERS = (*tuple(_SERIES), "joint")
# A fit needs at least three readings spread over a month before a
# slope means anything; below that the trend is reported as such.
MIN_READINGS = 3
MIN_SPAN_DAYS = 30


def least_squares(points: list[tuple[float, float]]) -> tuple[float, float, float]:
    """Fit y = intercept + slope * x; return slope, intercept, rmse.

    The caller guarantees at least two distinct x values. RMSE is
    in y units, so a reader can judge the fit against the
    threshold distance without a statistics table.
    """
    count = len(points)
    mean_x = sum(x for x, _ in points) / count
    mean_y = sum(y for _, y in points) / count
    sxx = sum((x - mean_x) ** 2 for x, _ in points)
    if sxx == 0:
        raise ValidationError("readings share one date; no trend can be fitted")
    slope = sum((x - mean_x) * (y - mean_y) for x, y in points) / sxx
    intercept = mean_y - slope * mean_x
    rmse = math.sqrt(sum((y - (intercept + slope * x)) ** 2 for x, y in points) / count)
    return slope, intercept, rmse


def _series_points(
    store: Store, register: str, component_id: int
) -> tuple[list[tuple[date, float]], float]:
    if register == "joint":
        return _joint_points(store, component_id)
    parent, readings, foreign_key, column, threshold = _SERIES[register]
    store.require_row(parent, component_id)
    rows = store.fetch_all(
        f"SELECT measured_on, {column} AS value FROM {readings} "
        f"WHERE {foreign_key} = ? ORDER BY measured_on, id",
        (component_id,),
    )
    points = [
        (parse_date(str(row["measured_on"]), "measured_on"), float(row["value"])) for row in rows
    ]
    if register == "cable":
        cable = store.require_row("stay_cables", component_id)
        threshold = float(cable["design_tension_kn"]) * 1.10
    return points, threshold


def _joint_points(store: Store, joint_id: int) -> tuple[list[tuple[date, float]], float]:
    """Reference-gap series for a joint, temperature-corrected.

    Raw gap readings swing with deck temperature, so fitting them
    directly would fit the seasons. Each reading is corrected to
    the 20 C reference gap first; the threshold is the closure
    margin, fitted as a falling series toward it.
    """
    joint = store.require_row("expansion_joints", joint_id)
    bridge = store.require_row("bridges", int(joint["bridge_id"]))
    rows = store.fetch_all(
        "SELECT measured_on, gap_mm, temperature_c FROM joint_readings "
        "WHERE joint_id = ? ORDER BY measured_on, id",
        (joint_id,),
    )
    points = [
        (
            parse_date(str(row["measured_on"]), "measured_on"),
            joints.reference_gap_mm(
                float(row["gap_mm"]), float(row["temperature_c"]), float(bridge["length_m"])
            ),
        )
        for row in rows
    ]
    return points, joints.MARGIN_ALERT_MM

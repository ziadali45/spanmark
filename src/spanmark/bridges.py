"""Bridge register: the asset every other record hangs from."""

from __future__ import annotations

from typing import Any

from spanmark.errors import NotFoundError, StateError
from spanmark.store import Store, utc_now
from spanmark.transitions import require_transition
from spanmark.validation import (
    optional_choice,
    require_choice,
    require_code,
    require_finite_range,
    require_int_range,
    require_positive,
    require_text,
    rows_with_state,
    state_result,
)

BRIDGE_STATUSES = ("open", "restricted", "closed", "retired")
# The fields a bridge is created with, in creation order: the CLI
# forwards them, CSV columns follow them, and JSON import requires
# them, so the list is stated once beside the register it describes.
BRIDGE_FIELDS = (
    "code",
    "name",
    "route",
    "crossing",
    "year_built",
    "length_m",
    "width_m",
    "lanes",
    "owner",
)
# Retired is terminal: a retired bridge leaves the inspection programme,
# so reopening one would silently resurrect obligations nobody scheduled.
STATUS_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "open": ("restricted", "closed", "retired"),
    "restricted": ("open", "closed", "retired"),
    "closed": ("restricted", "open", "retired"),
    "retired": (),
}


def create_bridge(
    store: Store,
    *,
    actor: str,
    code: str,
    name: str,
    route: str,
    crossing: str,
    year_built: int,
    length_m: float,
    width_m: float,
    lanes: int,
    owner: str,
) -> dict[str, Any]:
    values = {
        "code": require_code(code),
        "name": require_text(name, "name"),
        "route": require_text(route, "route", max_length=80),
        "crossing": require_text(crossing, "crossing"),
        "year_built": require_int_range(year_built, "year_built", 1700, 2100),
        "length_m": require_positive(length_m, "length_m"),
        "width_m": require_positive(width_m, "width_m", max_value=200.0),
        "lanes": require_int_range(lanes, "lanes", 1, 20),
        "owner": require_text(owner, "owner"),
        "status": "open",
        "created_at": utc_now(),
    }
    return store.create_coded("bridges", values, actor, "bridge", "bridge")


def get_bridge(store: Store, bridge_id: int) -> dict[str, Any]:
    return store.require_row("bridges", bridge_id)


def get_bridge_by_code(store: Store, code: str) -> dict[str, Any]:
    row = store.fetch_one("SELECT * FROM bridges WHERE code = ?", (require_code(code),))
    if row is None:
        raise NotFoundError(f"bridge {code} not found")
    return row


def list_bridges(
    store: Store, *, status: str | None = None, search: str | None = None
) -> list[dict[str, Any]]:
    optional_choice(status, "status", BRIDGE_STATUSES)
    pattern = None
    if search is not None:
        # Escape LIKE wildcards so a search for "50%" cannot match everything.
        escaped = search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{escaped}%"
    return rows_with_state(
        store.fetch_all(
            """
            SELECT * FROM bridges
            WHERE (? IS NULL OR status = ?)
              AND (? IS NULL OR name LIKE ? ESCAPE '\\' OR code LIKE ? ESCAPE '\\'
                   OR route LIKE ? ESCAPE '\\')
            ORDER BY code
            """,
            (status, status, pattern, pattern, pattern, pattern),
        ),
        lambda row: f"bridge_{row['status']}",
    )


def set_bridge_status(store: Store, *, actor: str, bridge_id: int, status: str) -> dict[str, Any]:
    require_choice(status, "status", BRIDGE_STATUSES)
    with store.transaction():
        bridge = store.require_row("bridges", bridge_id)
        current = str(bridge["status"])
        if status == current:
            raise StateError(f"bridge is already {status}")
        require_transition(STATUS_TRANSITIONS, label="bridge", current=current, target=status)
        if status == "retired":
            open_work = store.fetch_one(
                "SELECT COUNT(*) AS n FROM work_orders WHERE bridge_id = ? "
                "AND status IN ('approved', 'scheduled', 'in_progress')",
                (bridge_id,),
            )
            if open_work is not None and int(open_work["n"]) > 0:
                raise StateError("bridge has open work orders and cannot retire")
        return store.set_status("bridges", bridge_id, status, actor, "bridge", current)


def record_completeness(
    *,
    elements_recorded_share: float,
    spans_recorded_share: float,
    inspections_recorded_share: float,
    drawings_held_share: float,
    load_rating_current: int,
) -> dict[str, Any]:
    """How much of a bridge the register actually knows.

    Every downstream number — health, risk, value — is
    computed from the record, and a bridge whose elements
    were never enumerated scores the health of the
    elements somebody happened to write down. Completeness
    weights the parts by what they feed: elements and
    spans carry condition and quantity, inspections carry
    recency, drawings carry the ability to plan work
    without a survey, and a current load rating is the
    one field whose absence should stop a restriction
    decision being made from the desk at all.
    """
    elements = require_finite_range(elements_recorded_share, "elements_recorded_share", 0.0, 1.0)
    spans = require_finite_range(spans_recorded_share, "spans_recorded_share", 0.0, 1.0)
    inspections = require_finite_range(
        inspections_recorded_share, "inspections_recorded_share", 0.0, 1.0
    )
    drawings = require_finite_range(drawings_held_share, "drawings_held_share", 0.0, 1.0)
    rating = require_int_range(load_rating_current, "load_rating_current", 0, 1)
    score = 0.3 * elements + 0.2 * spans + 0.2 * inspections + 0.15 * drawings + 0.15 * rating
    if rating == 0:
        verdict = "no_current_load_rating_on_record"
    elif score >= 0.9:
        verdict = "record_complete_for_decisions"
    elif score >= 0.7:
        verdict = "record_usable_with_gaps_named"
    else:
        verdict = "record_too_thin_to_rely_on"
    return state_result(
        verdict,
        completeness_score=round(score, 4),
        weakest_part=min(
            (
                ("elements", elements),
                ("spans", spans),
                ("inspections", inspections),
                ("drawings", drawings),
                ("load_rating", float(rating)),
            ),
            key=lambda part: part[1],
        )[0],
    )


def status_dwell(
    *,
    bridges_restricted: int,
    bridges_closed: int,
    median_restricted_days: float,
    median_closed_days: float,
    restrictions_without_review_date: int,
) -> dict[str, Any]:
    """How long bridges live under restriction or closure.

    A restriction is meant to be a bridge's temporary
    state while repair is arranged; when the median
    restricted bridge has been restricted for years,
    restriction has become the management strategy and
    the repair programme is fictional. Closed bridges
    dwell differently: a long-closed bridge with no
    replacement decision is blight with a fence around
    it. Restrictions without a review date outrank the
    medians, because a restriction nobody is scheduled
    to reconsider will outlive everyone who imposed it.
    """
    restricted = require_finite_range(
        float(bridges_restricted), "bridges_restricted", 0.0, 1_000_000.0
    )
    closed = require_finite_range(float(bridges_closed), "bridges_closed", 0.0, 1_000_000.0)
    restricted_days = require_finite_range(
        median_restricted_days, "median_restricted_days", 0.0, 100_000.0
    )
    closed_days = require_finite_range(median_closed_days, "median_closed_days", 0.0, 100_000.0)
    unreviewed = require_finite_range(
        float(restrictions_without_review_date),
        "restrictions_without_review_date",
        0.0,
        1_000_000.0,
    )
    if restricted > 0 and unreviewed / restricted >= 0.5:
        verdict = "restrictions_without_review_dates"
    elif restricted_days >= 1_095.0:
        verdict = "restriction_has_become_the_strategy"
    elif closed_days >= 1_825.0 and closed > 0:
        verdict = "closed_bridges_awaiting_a_decision"
    elif restricted_days <= 180.0:
        verdict = "restrictions_turning_over"
    else:
        verdict = "status_dwell_watch"
    return state_result(
        verdict,
        bridges_restricted=int(restricted),
        bridges_closed=int(closed),
        median_restricted_days=restricted_days,
        median_closed_days=closed_days,
    )


def inventory_currency(
    *,
    bridges_total: int,
    bridges_verified_last_cycle: int,
    median_years_since_verification: float,
    fields_changed_share: float,
    bridges_not_found_share: float,
) -> dict[str, Any]:
    """Whether the inventory still describes the ground.

    Verification coverage and age state currency;
    changed fields state drift rate; not-found
    bridges state whether the register invents
    structures the ground has lost.
    """
    total = require_finite_range(float(bridges_total), "bridges_total", 1.0, 1_000_000.0)
    verified = require_finite_range(
        float(bridges_verified_last_cycle), "bridges_verified_last_cycle", 0.0, 1_000_000.0
    )
    median = require_finite_range(
        median_years_since_verification, "median_years_since_verification", 0.0, 1_000.0
    )
    changed = require_finite_range(fields_changed_share, "fields_changed_share", 0.0, 1.0)
    missing = require_finite_range(bridges_not_found_share, "bridges_not_found_share", 0.0, 1.0)
    coverage = verified / total
    if missing >= 0.02:
        verdict = "register_invents_bridges_ground_lost"
    elif median >= 10.0:
        verdict = "median_bridge_unverified_a_decade"
    elif coverage < 0.5:
        verdict = "half_the_inventory_unverified"
    elif changed >= 0.3:
        verdict = "inventory_drifts_fast_verify_often"
    else:
        verdict = "inventory_current"
    return state_result(
        verdict,
        verification_coverage_share=round(coverage, 4),
        median_years_since_verification=median,
        bridges_not_found_share=missing,
    )

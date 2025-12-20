"""Load ratings: how much weight a bridge may legally carry.

Inventory rating is the load that can cross indefinitely, operating
rating the occasional heavier load, and the posted limit what signs
actually say. The three must nest: posted <= operating, and inventory
<= operating, or the posting contradicts the engineering.
"""

from __future__ import annotations

from typing import Any

from spanmark.store import Store
from spanmark.validation import (
    first_failure_state,
    parse_date,
    require_below,
    require_choice,
    require_count,
    require_finite_range,
    require_positive,
    require_share,
    require_text,
    require_window,
    rows_with_state,
    state_result,
)

RATING_METHODS = ("lrfd", "lfr", "asr", "engineering_judgement")


def _require_bridge(store: Store, bridge_id: int) -> None:
    """Fail before rating work touches a bridge that does not exist."""
    store.require_row("bridges", bridge_id)


def _as_of_day(as_of: str) -> str:
    """The rating date as an ISO day, parsed the same way in every view."""
    return parse_date(as_of, "as_of").isoformat()


def record_rating(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    method: str,
    inventory_t: float,
    operating_t: float,
    engineer: str,
    effective_on: str,
    expires_on: str,
    posted_t: float | None = None,
) -> dict[str, Any]:
    inventory = require_positive(inventory_t, "inventory_t", max_value=1000.0)
    operating = require_positive(operating_t, "operating_t", max_value=1000.0)
    require_below(inventory, "inventory_t", operating, "operating_t", allow_equal=True)
    posted = None
    if posted_t is not None:
        posted = require_positive(posted_t, "posted_t", max_value=1000.0)
        require_below(posted, "posted_t", operating, "operating_t", allow_equal=True)
    effective, expires = require_window(
        effective_on,
        expires_on,
        start_field="effective_on",
        end_field="expires_on",
        strict=True,
    )
    values: dict[str, Any] = {
        "bridge_id": bridge_id,
        "method": require_choice(method, "method", RATING_METHODS),
        "inventory_t": inventory,
        "operating_t": operating,
        "posted_t": posted,
        "engineer": require_text(engineer, "engineer", max_length=120),
        "effective_on": effective.isoformat(),
        "expires_on": expires.isoformat(),
    }
    with store.transaction():
        _require_bridge(store, bridge_id)
        detail = f"posted {posted}"
        return store.create_row("load_ratings", values, actor, "load_rating", detail, "record")


def current_rating(store: Store, bridge_id: int, *, as_of: str) -> dict[str, Any] | None:
    """The rating in force on a date: latest effective, not yet expired."""
    _require_bridge(store, bridge_id)
    day = _as_of_day(as_of)
    return store.fetch_one(
        """
        SELECT * FROM load_ratings
        WHERE bridge_id = ? AND effective_on <= ? AND expires_on >= ?
        ORDER BY effective_on DESC, id DESC LIMIT 1
        """,
        (bridge_id, day, day),
    )


def list_ratings(store: Store, bridge_id: int) -> list[dict[str, Any]]:
    return rows_with_state(
        store.rows_on_bridge("load_ratings", bridge_id, "effective_on DESC, id DESC"),
        lambda row: "rating_recorded",
    )


def expiring_ratings(store: Store, *, as_of: str, within_days: int = 90) -> list[dict[str, Any]]:
    window = require_count(within_days, "within_days", max_count=36_500, min_count=0)
    day = _as_of_day(as_of)
    return store.fetch_all(
        """
        SELECT r.*, b.code AS bridge_code,
               CAST(julianday(r.expires_on) - julianday(?) AS INTEGER) AS days_left
        FROM load_ratings r JOIN bridges b ON b.id = r.bridge_id
        WHERE r.expires_on >= ? AND r.expires_on <= date(?, '+' || ? || ' days')
          AND r.id = (
              SELECT r2.id FROM load_ratings r2
              WHERE r2.bridge_id = r.bridge_id AND r2.effective_on <= ?
              ORDER BY r2.effective_on DESC, r2.id DESC LIMIT 1
          )
        ORDER BY r.expires_on, r.id
        """,
        (day, day, day, window, day),
    )


def posting_consistency(
    *,
    inventory_tonnes: float,
    operating_tonnes: float,
    posted_tonnes: float,
    heaviest_regular_tonnes: float,
    detour_km: float,
) -> dict[str, Any]:
    """Whether the sign, the rating, and the traffic agree.

    Three numbers describe one bridge to three audiences:
    the inventory rating to the engineer, the operating
    rating to the permit office, and the posted limit to
    the driver who will never read either. When the sign
    allows more than the operating rating, the posting is
    an engineering error with legal force. When it allows
    far less than the inventory rating, the network pays
    a detour for capacity it already owns. And when the
    heaviest regular vehicle exceeds the posting, the
    choice is enforcement, a permit regime, or a sign
    everyone has learned to ignore — the last being the
    worst outcome, because it teaches drivers that every
    posting is negotiable.
    """
    inventory = require_finite_range(inventory_tonnes, "inventory_tonnes", 0.0, 1_000.0)
    operating = require_finite_range(operating_tonnes, "operating_tonnes", 0.0, 1_000.0)
    posted = require_finite_range(posted_tonnes, "posted_tonnes", 0.0, 1_000.0)
    heaviest = require_finite_range(
        heaviest_regular_tonnes, "heaviest_regular_tonnes", 0.0, 1_000.0
    )
    detour = require_finite_range(detour_km, "detour_km", 0.0, 2_000.0)
    verdict = first_failure_state(
        (posted > operating, "posted_above_operating_rating_correct_sign"),
        (inventory > operating, "inventory_above_operating_rating_recheck"),
        (heaviest > posted, "regular_traffic_exceeds_posting"),
        (posted < 0.7 * inventory, "posting_wastes_rated_capacity"),
        ok_state="posting_consistent_with_ratings",
    )
    return state_result(
        verdict,
        posting_headroom_tonnes=round(posted - heaviest, 2),
        unused_inventory_tonnes=round(inventory - posted, 2),
        detour_km_if_enforced=detour,
    )


def rating_currency(
    *,
    bridges_total: int,
    bridges_with_current_rating: int,
    bridges_rating_over_ten_years: int,
    bridges_never_rated: int,
    posted_bridges: int,
) -> dict[str, Any]:
    """Whether load ratings describe the network as it stands.

    A rating is a statement about a bridge on a day;
    deterioration, overlays, and changed traffic all
    erode it afterwards. A network where a material
    share of ratings predate the last decade of
    deterioration is navigating by old charts, and
    bridges never rated are worse — their capacity is
    assumed by every routing decision that crosses
    them. Posted bridges with stale ratings cut both
    ways: the posting may be needlessly restricting
    freight or, worse, the bridge may have weakened
    past even its posted limit since anyone checked.
    """
    total = require_finite_range(float(bridges_total), "bridges_total", 1.0, 1_000_000.0)
    current = require_finite_range(
        float(bridges_with_current_rating), "bridges_with_current_rating", 0.0, 1_000_000.0
    )
    stale = require_finite_range(
        float(bridges_rating_over_ten_years), "bridges_rating_over_ten_years", 0.0, 1_000_000.0
    )
    never = require_finite_range(
        float(bridges_never_rated), "bridges_never_rated", 0.0, 1_000_000.0
    )
    posted = require_finite_range(float(posted_bridges), "posted_bridges", 0.0, 1_000_000.0)
    current_share = current / total
    never_share = never / total
    verdict = first_failure_state(
        (never_share >= 0.1, "tenth_of_network_never_rated"),
        (stale / total >= 0.3, "ratings_predate_a_decade_of_decay"),
        (posted > 0 and current_share < 0.8, "posted_bridges_on_stale_ratings"),
        (current_share >= 0.95, "ratings_current_across_network"),
        ok_state="rating_currency_partial",
    )
    return state_result(
        verdict,
        current_rating_share=round(current_share, 4),
        never_rated_share=round(never_share, 4),
        stale_rating_share=round(stale / total, 4),
        posted_bridges=int(posted),
    )


def rating_margin_distribution(
    *,
    bridges_rated: int,
    bridges_within_ten_percent_of_limit: int,
    median_rating_factor: float,
    bridges_below_one_share: float,
    permit_loads_over_rating_share: float,
) -> dict[str, Any]:
    """How much margin the rated stock actually carries.

    A network whose median rating factor hovers
    near one is a network one deterioration step
    from postings everywhere. Within-ten-percent
    share states the queue for restriction;
    permits over rating state whether the limit
    is enforced or decorative.
    """
    rated = require_finite_range(float(bridges_rated), "bridges_rated", 1.0, 1_000_000.0)
    near = require_finite_range(
        float(bridges_within_ten_percent_of_limit),
        "bridges_within_ten_percent_of_limit",
        0.0,
        1_000_000.0,
    )
    median = require_finite_range(median_rating_factor, "median_rating_factor", 0.0, 100.0)
    below = require_share(bridges_below_one_share, "bridges_below_one_share")
    permits = require_share(permit_loads_over_rating_share, "permit_loads_over_rating_share")
    near_share = near / rated
    verdict = first_failure_state(
        (permits >= 0.05, "permits_routinely_over_rating"),
        (below >= 0.1, "tenth_of_stock_below_rating_one"),
        (near_share >= 0.3, "third_of_stock_near_posting"),
        (median >= 1.5, "ratings_carry_comfortable_margin"),
        ok_state="rating_margins_ordinary",
    )
    return state_result(
        verdict,
        near_limit_share=round(near_share, 4),
        median_rating_factor=median,
        below_one_share=below,
    )

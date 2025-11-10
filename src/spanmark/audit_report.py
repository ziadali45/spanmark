"""Audit trail reporting: who did what, and entity history."""

from __future__ import annotations

from typing import Any

from spanmark.store import Store
from spanmark.validation import (
    require_count,
    require_finite_range,
    require_int_range,
    require_window,
    rows_with_state,
    state_result,
)


def actor_activity(store: Store) -> list[dict[str, Any]]:
    return rows_with_state(
        store.fetch_all(
            """
            SELECT actor, COUNT(*) AS actions,
                   COUNT(DISTINCT entity) AS entity_kinds,
                   MIN(created_at) AS first_action_at,
                   MAX(created_at) AS last_action_at
            FROM audit_log
            GROUP BY actor
            ORDER BY actions DESC, actor
            """
        ),
        lambda row: "actor_active_in_trail",
    )


def entity_history(store: Store, *, entity: str, entity_id: int) -> list[dict[str, Any]]:
    return store.rows("audit_log", "id", "entity = ? AND entity_id = ?", (entity, entity_id))


def actions_between(store: Store, *, starts_on: str, ends_on: str) -> list[dict[str, Any]]:
    starts, ends = require_window(starts_on, ends_on)
    return store.fetch_all(
        """
        SELECT DATE(created_at) AS day, entity, action, COUNT(*) AS actions
        FROM audit_log
        WHERE DATE(created_at) >= ? AND DATE(created_at) <= ?
        GROUP BY day, entity, action
        ORDER BY day, entity, action
        """,
        (starts.isoformat(), ends.isoformat()),
    )


def recent_actions(store: Store, *, limit: int = 50) -> list[dict[str, Any]]:
    rows = require_count(limit, "limit", max_count=1000)
    return store.rows("audit_log", "id DESC", limit=rows)


def audit_coverage(
    *,
    mutations_in_period: int,
    mutations_with_actor: int,
    mutations_with_detail: int,
    distinct_actors: int,
    largest_actor_share: float,
) -> dict[str, Any]:
    """Whether the audit trail can answer for the register.

    An audit log earns its keep on the bad day: the
    posting that changed, the defect that closed itself,
    the budget that moved. That day, the questions are
    who, when, and what exactly — and a log where a
    third of mutations carry no actor, or no detail
    beyond the verb, answers none of them while looking
    reassuringly long. Coverage therefore measures the
    shares that carry an actor and a detail, not the row
    count. Concentration is the quieter failure: when
    one actor performs nearly every mutation, the trail
    may be complete and still useless, because a shared
    login is an anonymous login with better formatting,
    and every entry attests to a credential rather than
    a person. Both failures are fixable only forward —
    history cannot be re-attested — which is why the
    measure belongs in routine reporting rather than in
    the incident review that discovers it.
    """
    total = require_int_range(mutations_in_period, "mutations_in_period", 1, 10_000_000)
    with_actor = require_int_range(mutations_with_actor, "mutations_with_actor", 0, 10_000_000)
    with_detail = require_int_range(mutations_with_detail, "mutations_with_detail", 0, 10_000_000)
    actors = require_int_range(distinct_actors, "distinct_actors", 0, 100_000)
    largest = require_finite_range(largest_actor_share, "largest_actor_share", 0.0, 1.0)
    actor_share = with_actor / total
    detail_share = with_detail / total
    if actor_share < 0.95:
        verdict = "mutations_without_actor_present"
    elif largest >= 0.9 and actors <= 2:
        verdict = "audit_actor_is_a_shared_login"
    elif detail_share < 0.8:
        verdict = "audit_detail_too_thin_to_reconstruct"
    else:
        verdict = "audit_trail_can_answer"
    return state_result(
        verdict,
        actor_coverage_share=round(actor_share, 4),
        detail_coverage_share=round(detail_share, 4),
        distinct_actors=actors,
        largest_actor_share=largest,
    )


def audit_retention(
    *,
    audit_rows: int,
    oldest_audit_years: float,
    retention_years_required: float,
    mutations_last_year: int,
    storage_mb: float,
) -> dict[str, Any]:
    """Whether the audit trail is kept long enough to matter.

    Audit rows are the register's memory of who changed
    what, and their value peaks years later when a
    posting or a failure is questioned. Retention
    shorter than the inspection cycle means the trail
    cannot answer the first question an inquiry asks.
    Growth rate states the other side honestly: rows
    per year and megabytes say what keeping the memory
    costs, which is usually trivial beside the cost of
    not having it — a comparison worth making in
    numbers before anyone proposes pruning for tidiness.
    """
    rows = require_finite_range(float(audit_rows), "audit_rows", 0.0, 100_000_000.0)
    oldest = require_finite_range(oldest_audit_years, "oldest_audit_years", 0.0, 200.0)
    required = require_finite_range(
        retention_years_required, "retention_years_required", 0.0, 200.0
    )
    mutations = require_finite_range(
        float(mutations_last_year), "mutations_last_year", 0.0, 100_000_000.0
    )
    storage = require_finite_range(storage_mb, "storage_mb", 0.0, 1_000_000.0)
    years_kept = rows / mutations if mutations else oldest
    if oldest < required:
        verdict = "audit_retention_shorter_than_required"
    elif mutations and years_kept < required:
        verdict = "audit_growth_will_breach_retention"
    elif storage >= 10_000.0:
        verdict = "audit_storage_material_archive_cold_years"
    else:
        verdict = "audit_retention_sound"
    return state_result(
        verdict,
        oldest_audit_years=oldest,
        retention_years_required=required,
        implied_years_kept=round(years_kept, 2),
        storage_mb=storage,
    )


def audit_actor_concentration(
    *,
    actors_total: int,
    mutations_last_year: int,
    largest_actor_share: float,
    shared_account_share: float,
    dormant_actors_with_access: int,
) -> dict[str, Any]:
    """Whether the audit trail can attribute actions to people.

    Shared accounts dissolve attribution; one actor
    making most mutations is either a bottleneck or
    a borrowed login; dormant access is tomorrow's
    unattributed change. Concentration states
    whether the trail names people or just activity.
    """
    actors = require_finite_range(float(actors_total), "actors_total", 1.0, 1_000_000.0)
    mutations = require_finite_range(
        float(mutations_last_year), "mutations_last_year", 0.0, 100_000_000.0
    )
    largest = require_finite_range(largest_actor_share, "largest_actor_share", 0.0, 1.0)
    shared = require_finite_range(shared_account_share, "shared_account_share", 0.0, 1.0)
    dormant = require_finite_range(
        float(dormant_actors_with_access), "dormant_actors_with_access", 0.0, 1_000_000.0
    )
    if shared >= 0.3:
        verdict = "shared_accounts_dissolve_attribution"
    elif largest >= 0.7:
        verdict = "one_actor_makes_most_changes"
    elif dormant >= actors * 0.5:
        verdict = "half_the_access_dormant"
    elif mutations == 0:
        verdict = "no_mutations_to_attribute"
    else:
        verdict = "attribution_healthy"
    return state_result(
        verdict,
        largest_actor_share=largest,
        shared_account_share=shared,
        dormant_actors=int(dormant),
    )

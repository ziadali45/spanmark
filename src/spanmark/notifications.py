"""Plain-text digest rendering for email or chat paste.

Rendering only: every number comes from planning.due_digest and the
quality report, so the text can never disagree with the JSON answer
for the same date.
"""

from __future__ import annotations

from typing import Any

from spanmark import planning, quality
from spanmark.store import Store
from spanmark.validation import require_finite_range, require_int_range, state_result


def _section(title: str, rows: list[dict[str, Any]], fields: tuple[str, ...]) -> list[str]:
    heading = f"{title} ({len(rows)})"
    body = ["  " + "  ".join(f"{field}={row.get(field)}" for field in fields) for row in rows]
    return [heading, *(body or ["  none"])]


def digest_text(store: Store, *, as_of: str, horizon_days: int = 90) -> str:
    digest = planning.due_digest(store, as_of=as_of, horizon_days=horizon_days)
    report = quality.quality_report(store, as_of=as_of)
    lines = [
        f"Spanmark digest for {as_of} (next {horizon_days} days)",
        f"Attention items: {digest['attention_count']}",
        f"Data quality issues: {report['issue_count']}",
        "",
    ]
    sections = (
        (
            "Overdue inspections",
            "overdue_inspections",
            ("bridge_code", "kind", "due_on", "days_overdue"),
        ),
        (
            "Upcoming inspections",
            "upcoming_inspections",
            ("bridge_code", "kind", "due_on", "inspector"),
        ),
        ("Expiring load ratings", "expiring_ratings", ("bridge_code", "expires_on", "days_left")),
        (
            "Expiring contractor insurance",
            "expiring_insurance",
            ("code", "name", "insurance_expiry"),
        ),
    )
    for title, key, fields in sections:
        lines += _section(title, digest[key], fields)
    return "\n".join(lines)


def digest_burden(
    *,
    attention_items: int,
    items_actioned_share: float,
    repeat_items_share: float,
    digest_interval_days: float,
    recipients: int,
) -> dict[str, Any]:
    """Whether the digest still changes behaviour.

    A digest exists to convert a register into action,
    and it fails in a recognisable way: the same items
    recur week after week, recipients learn the message
    contains nothing new, and the one week it does is
    the week nobody reads it. Burden therefore weighs
    the actioned share against the repeat share — a
    digest whose items are mostly repeats is reporting
    a management failure in the format of a reminder —
    and the interval against the rate items arrive,
    because a monthly digest of weekly problems is a
    history lesson. Recipients matter last: a digest
    sent to everyone is owned by no one, and the items
    actioned share usually says so before anyone admits
    it in a meeting.
    """
    items = require_int_range(attention_items, "attention_items", 0, 10_000_000)
    actioned = require_finite_range(items_actioned_share, "items_actioned_share", 0.0, 1.0)
    repeat = require_finite_range(repeat_items_share, "repeat_items_share", 0.0, 1.0)
    interval = require_finite_range(digest_interval_days, "digest_interval_days", 0.0, 366.0)
    audience = require_int_range(recipients, "recipients", 0, 100_000)
    if repeat >= 0.7:
        verdict = "digest_repeating_unactioned_items"
    elif actioned < 0.3 and items > 0:
        verdict = "digest_not_changing_behaviour"
    elif interval > 31.0:
        verdict = "digest_too_infrequent_for_its_items"
    elif audience == 0:
        verdict = "digest_has_no_recipients"
    else:
        verdict = "digest_earning_its_send"
    return state_result(
        verdict,
        attention_items=items,
        actioned_share=actioned,
        repeat_share=repeat,
        recipients=audience,
    )


def alert_escalation(
    *,
    alerts_sent: int,
    alerts_acknowledged: int,
    median_ack_hours: float,
    alerts_escalated: int,
    critical_alerts_unacked: int,
) -> dict[str, Any]:
    """Whether urgent alerts reach a human who acts.

    An alert system measures itself by sends; the
    network experiences it by acknowledgements. A
    critical alert unacknowledged is a warning that
    existed only in a log, and escalation share states
    how often the first human did not answer. Median
    acknowledgement time separates a watched system
    from a mailbox: alerts acknowledged next business
    day are reports wearing urgent clothing, and
    sending more of them trains recipients to ignore
    the channel the real emergency will need.
    """
    sent = require_finite_range(float(alerts_sent), "alerts_sent", 1.0, 1_000_000.0)
    acked = require_finite_range(
        float(alerts_acknowledged), "alerts_acknowledged", 0.0, 1_000_000.0
    )
    median = require_finite_range(median_ack_hours, "median_ack_hours", 0.0, 100_000.0)
    escalated = require_finite_range(float(alerts_escalated), "alerts_escalated", 0.0, 1_000_000.0)
    critical = require_finite_range(
        float(critical_alerts_unacked), "critical_alerts_unacked", 0.0, 1_000_000.0
    )
    ack_share = acked / sent
    escalation_share = escalated / sent
    if critical > 0:
        verdict = "critical_alerts_unacknowledged"
    elif ack_share < 0.5:
        verdict = "majority_of_alerts_unanswered"
    elif median >= 24.0:
        verdict = "alerts_acknowledged_next_day_reports_not_alerts"
    elif escalation_share >= 0.3:
        verdict = "first_human_often_does_not_answer"
    else:
        verdict = "alerts_reach_a_human"
    return state_result(
        verdict,
        acknowledgement_share=round(ack_share, 4),
        escalation_share=round(escalation_share, 4),
        median_ack_hours=median,
        critical_alerts_unacked=int(critical),
    )


def alert_signal_quality(
    *,
    alerts_sent: int,
    alerts_actioned: int,
    alerts_false_positive: int,
    median_alerts_per_person_week: float,
    alerts_muted_share: float,
) -> dict[str, Any]:
    """Whether alerts still mean anything to recipients.

    Actioned share is precision from the human
    side; false positives are precision from the
    system side; muted share is the verdict
    recipients deliver themselves. Volume per
    person states whether attention can survive.
    """
    sent = require_finite_range(float(alerts_sent), "alerts_sent", 1.0, 100_000_000.0)
    actioned = require_finite_range(float(alerts_actioned), "alerts_actioned", 0.0, 100_000_000.0)
    false_positive = require_finite_range(
        float(alerts_false_positive), "alerts_false_positive", 0.0, 100_000_000.0
    )
    weekly = require_finite_range(
        median_alerts_per_person_week, "median_alerts_per_person_week", 0.0, 100_000.0
    )
    muted = require_finite_range(alerts_muted_share, "alerts_muted_share", 0.0, 1.0)
    actioned_share = actioned / sent
    false_share = false_positive / sent
    if muted >= 0.3:
        verdict = "recipients_muting_the_alerts"
    elif false_share >= 0.5:
        verdict = "half_the_alerts_false"
    elif weekly >= 50.0:
        verdict = "alert_volume_exceeds_attention"
    elif actioned_share >= 0.8:
        verdict = "alerts_mostly_actioned_signal"
    else:
        verdict = "alert_signal_partial"
    return state_result(
        verdict,
        actioned_share=round(actioned_share, 4),
        false_positive_share=round(false_share, 4),
        alerts_muted_share=muted,
    )

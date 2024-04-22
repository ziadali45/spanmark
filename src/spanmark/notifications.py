"""Plain-text digest rendering for email or chat paste.

Rendering only: every number comes from planning.due_digest and the
quality report, so the text can never disagree with the JSON answer
for the same date.
"""

from __future__ import annotations

from typing import Any

from spanmark import planning, quality
from spanmark.store import Store


def _section(title: str, rows: list[dict[str, Any]], fields: tuple[str, ...]) -> list[str]:
    lines = [f"{title} ({len(rows)})"]
    if not rows:
        lines.append("  none")
        return lines
    for row in rows:
        lines.append("  " + "  ".join(f"{field}={row.get(field)}" for field in fields))
    return lines


def digest_text(store: Store, *, as_of: str, horizon_days: int = 90) -> str:
    digest = planning.due_digest(store, as_of=as_of, horizon_days=horizon_days)
    report = quality.quality_report(store, as_of=as_of)
    lines = [
        f"Spanmark digest for {as_of} (next {horizon_days} days)",
        f"Attention items: {digest['attention_count']}",
        f"Data quality issues: {report['issue_count']}",
        "",
    ]
    lines += _section(
        "Overdue inspections",
        digest["overdue_inspections"],
        ("bridge_code", "kind", "due_on", "days_overdue"),
    )
    lines += _section(
        "Upcoming inspections",
        digest["upcoming_inspections"],
        ("bridge_code", "kind", "due_on", "inspector"),
    )
    lines += _section(
        "Expiring load ratings",
        digest["expiring_ratings"],
        ("bridge_code", "expires_on", "days_left"),
    )
    lines += _section(
        "Expiring contractor insurance",
        digest["expiring_insurance"],
        ("code", "name", "insurance_expiry"),
    )
    return "\n".join(lines)

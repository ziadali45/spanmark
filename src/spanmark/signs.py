"""Posted signs: what the road tells drivers, checked vs ratings.

A load-posting sign whose legend disagrees with the current posted
rating is a safety defect in its own right, so the check is a query,
not a report someone has to remember to run.
"""

from __future__ import annotations

import re
from typing import Any

from spanmark import ratings
from spanmark.errors import ValidationError
from spanmark.store import Store
from spanmark.validation import (
    optional_choice,
    parse_date,
    require_choice,
    require_finite_range,
    require_int_range,
    require_positive,
    require_text,
    rows_with_state,
    state_result,
    utilisation_state,
)

SIGN_KINDS = ("load_posting", "clearance", "speed", "warning", "information")
_TONNES_RE = re.compile(r"^(\d+(?:\.\d+)?)\s*t$")


def parse_posted_legend(legend: str) -> float:
    match = _TONNES_RE.match(legend.strip().lower())
    if match is None:
        raise ValidationError("load posting legend must look like '32 t'")
    return float(match.group(1))


def install_sign(
    store: Store,
    *,
    actor: str,
    bridge_id: int,
    kind: str,
    legend: str,
    installed_on: str,
    condition: int,
) -> dict[str, Any]:
    kind = require_choice(kind, "kind", SIGN_KINDS)
    legend = require_text(legend, "legend", max_length=80)
    if kind == "load_posting":
        parse_posted_legend(legend)
    values: dict[str, Any] = {
        "bridge_id": bridge_id,
        "kind": kind,
        "legend": legend,
        "installed_on": parse_date(installed_on, "installed_on").isoformat(),
        "condition": require_int_range(condition, "condition", 0, 9),
    }
    return store.create_on_bridge("signs", values, actor, "sign", detail=kind, action="install")


def list_signs(
    store: Store, *, bridge_id: int | None = None, kind: str | None = None
) -> list[dict[str, Any]]:
    optional_choice(kind, "kind", SIGN_KINDS)
    return rows_with_state(
        store.fetch_all(
            "SELECT s.*, b.code AS bridge_code FROM signs s "
            "JOIN bridges b ON b.id = s.bridge_id "
            "WHERE (? IS NULL OR s.bridge_id = ?) AND (? IS NULL OR s.kind = ?) "
            "ORDER BY b.code, s.kind, s.id",
            (bridge_id, bridge_id, kind, kind),
        ),
        lambda row: f"sign_{row['kind']}",
    )


def posting_mismatches(store: Store, *, as_of: str) -> list[dict[str, Any]]:
    """Load signs disagreeing with the current posted rating."""
    day = parse_date(as_of, "as_of").isoformat()
    signs = list_signs(store, kind="load_posting")
    mismatches: list[dict[str, Any]] = []
    for sign in signs:
        rating = ratings.current_rating(store, int(sign["bridge_id"]), as_of=day)
        sign_t = parse_posted_legend(str(sign["legend"]))
        if rating is None:
            mismatches.append({**sign, "issue": "no_current_rating", "sign_t": sign_t})
        elif rating["posted_t"] is None:
            mismatches.append({**sign, "issue": "rating_not_posted", "sign_t": sign_t})
        elif float(rating["posted_t"]) != sign_t:
            mismatches.append(
                {
                    **sign,
                    "issue": "legend_differs",
                    "sign_t": sign_t,
                    "posted_t": rating["posted_t"],
                }
            )
    return mismatches


def poor_signs(store: Store, *, max_condition: int = 3) -> list[dict[str, Any]]:
    require_int_range(max_condition, "max_condition", 0, 9)
    return store.fetch_all(
        "SELECT s.*, b.code AS bridge_code FROM signs s "
        "JOIN bridges b ON b.id = s.bridge_id "
        "WHERE s.condition <= ? ORDER BY s.condition, b.code",
        (max_condition,),
    )


# Minimum maintained retroreflectivity by sign kind, candela
# per lux per square metre, for night legibility screening.
MIN_RETROREFLECTIVITY = {
    "load_posting": 250.0,
    "clearance": 250.0,
    "speed": 250.0,
    "warning": 200.0,
    "information": 100.0,
}
# Sheeting loses retroreflectivity roughly exponentially; this
# is the annual retention share for prismatic sheeting.
ANNUAL_RETENTION = 0.94


def retroreflectivity_assessment(
    *,
    sign_kind: str,
    initial_retroreflectivity: float,
    age_years: float,
) -> dict[str, Any]:
    """Screen a sign's night legibility from its age and sheeting.

    A sign readable at noon can be invisible at midnight;
    retroreflectivity decay is why sign replacement runs on a
    clock even when the face looks sound in daylight.
    """
    require_choice(sign_kind, "sign_kind", MIN_RETROREFLECTIVITY)
    initial = require_positive(
        initial_retroreflectivity, "initial_retroreflectivity", max_value=2_000.0
    )
    age = require_finite_range(age_years, "age_years", 0.0, 50.0)
    current = initial * ANNUAL_RETENTION**age
    minimum = MIN_RETROREFLECTIVITY[sign_kind]
    state = utilisation_state(
        minimum / current,
        over_state="replace",
        low_margin_state="watch",
        alert=1.0 / 1.25,
    )
    return state_result(
        state,
        sign_kind=sign_kind,
        current_retroreflectivity=round(current, 2),
        minimum_retroreflectivity=minimum,
    )
